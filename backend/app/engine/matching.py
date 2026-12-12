"""Synchronous price-time matching with a single sequence for orders and trades."""

from dataclasses import dataclass, replace
from itertools import count

from .order import CancelResult, NewOrder, Order, OrderStatus, OrderType, RejectReason, Side, positive_int
from .order_book import BookLevel, OrderBook
from .trace import ExecutionTrace, TraceFill
from .trade import Trade


@dataclass(frozen=True, slots=True)
class Snapshot:
    sim_tick: int
    bids: list[BookLevel]
    asks: list[BookLevel]
    best_bid: int | None
    best_ask: int | None
    mid: int | None
    last_trade_price: int | None
    spread: int | None


@dataclass(frozen=True, slots=True)
class SubmitResult:
    order: Order
    trades: list[Trade]
    trace: ExecutionTrace
    rejected: RejectReason | None


class Engine:
    def __init__(self) -> None:
        self._order_numbers = count(1)
        self._trade_numbers = count(1)
        self._sequence = count(1)
        self.reset()

    def reset(self, seed_orders: list[NewOrder] | None = None) -> None:
        """Start a fresh book. IDs and sequence numbers stay unique across resets."""
        self._book = OrderBook()
        self._sim_tick = 0
        self._last_trade_price: int | None = None
        for order_in in seed_orders or ():
            self.submit(order_in)

    def get_order(self, order_id: str) -> Order | None:
        return self._book.orders.get(order_id)

    def snapshot(self, depth: int = 10) -> Snapshot:
        if type(depth) is not int or depth < 0:
            raise ValueError("depth must be a nonnegative integer")
        bid = self._book.best(Side.BUY)
        ask = self._book.best(Side.SELL)
        best_bid = bid.price if bid is not None else None
        best_ask = ask.price if ask is not None else None
        mid = spread = None
        if best_bid is not None and best_ask is not None:
            mid = (best_bid + best_ask) // 2  # Report half-ticks at the lower tick.
            spread = best_ask - best_bid
        return Snapshot(
            sim_tick=self._sim_tick,
            bids=self._book.levels(Side.BUY, depth),
            asks=self._book.levels(Side.SELL, depth),
            best_bid=best_bid, best_ask=best_ask, mid=mid,
            last_trade_price=self._last_trade_price, spread=spread,
        )

    def _match(self, order: Order) -> tuple[list[Trade], list[TraceFill]]:
        buying = order.side == Side.BUY
        opposite = Side.SELL if buying else Side.BUY
        remaining = order.quantity
        trades: list[Trade] = []
        fills: list[TraceFill] = []
        while remaining:
            maker = self._book.best(opposite)
            if maker is None:
                break
            price = maker.price
            assert price is not None  # Only limit orders can rest.
            if order.price is not None and (
                (buying and price > order.price) or (not buying and price < order.price)
            ):
                break

            quantity = min(remaining, maker.resting_qty)
            remaining -= quantity
            maker_status = OrderStatus.FILLED if quantity == maker.resting_qty else OrderStatus.PARTIALLY_FILLED
            updated = replace(maker, filled_qty=maker.filled_qty + quantity, status=maker_status)
            depth_before = self._book.update_resting(updated)
            trades.append(Trade(
                id=f"T-{next(self._trade_numbers):06d}", seq=next(self._sequence),
                sim_tick=order.sim_tick, price=price, quantity=quantity,
                taker_order_id=order.id, maker_order_id=maker.id, taker_side=order.side,
            ))
            fills.append(TraceFill(
                step=len(fills) + 1, maker_order_id=maker.id, price=price, quantity=quantity,
                level_depth_before=depth_before, level_depth_after=depth_before - quantity,
            ))
            self._last_trade_price = price
        return trades, fills

    def submit(self, order_in: NewOrder) -> SubmitResult:
        rejected = order_in.rejection()
        self._sim_tick = max(self._sim_tick, order_in.sim_tick)
        before = self.snapshot(depth=0)
        # An invalid non-integer is never stored as an engine quantity or price.
        quantity = order_in.quantity if positive_int(order_in.quantity) else 0
        price = order_in.price if order_in.type == OrderType.LIMIT and positive_int(order_in.price) else None
        order = Order(
            id=f"O-{next(self._order_numbers):06d}", seq=next(self._sequence),
            sim_tick=order_in.sim_tick, owner=order_in.owner, side=order_in.side,
            type=order_in.type, quantity=quantity, price=price, filled_qty=0,
            status=OrderStatus.OPEN, cancelled_qty=0,
        )
        trades, fills = self._match(order) if rejected is None else ([], [])
        filled = sum(fill.quantity for fill in fills)
        remainder = quantity - filled
        cancelled = 0
        if rejected is not None:
            status = OrderStatus.REJECTED
            cancelled = remainder
        elif remainder == 0:
            status = OrderStatus.FILLED
        elif order.type == OrderType.MARKET:
            cancelled = remainder
            status = OrderStatus.PARTIALLY_FILLED if filled else OrderStatus.CANCELLED
            if not filled:
                rejected = RejectReason.NO_LIQUIDITY
        else:
            status = OrderStatus.PARTIALLY_FILLED if filled else OrderStatus.OPEN
        order = replace(order, filled_qty=filled, status=status, cancelled_qty=cancelled)
        self._book.record_submission(order)

        notional = sum(fill.price * fill.quantity for fill in fills)
        trace = ExecutionTrace(
            taker_order_id=order.id, side=order.side,
            requested_qty=quantity, filled_qty=filled, unfilled_qty=remainder,
            best_bid_before=before.best_bid, best_ask_before=before.best_ask, mid_before=before.mid,
            fills=fills, avg_price=notional / filled if filled else None,
            levels_consumed=len({fill.price for fill in fills}),
        )
        return SubmitResult(order, trades, trace, rejected)

    def cancel(self, order_id: str) -> CancelResult:
        order = self.get_order(order_id)
        if order is None:
            return CancelResult(None, 0, RejectReason.UNKNOWN_ORDER)
        quantity = order.resting_qty
        if not quantity:
            return CancelResult(order, 0, RejectReason.ALREADY_FINAL)
        updated = replace(order, cancelled_qty=order.cancelled_qty + quantity, status=OrderStatus.CANCELLED)
        self._book.update_resting(updated)
        return CancelResult(updated, quantity, None)
