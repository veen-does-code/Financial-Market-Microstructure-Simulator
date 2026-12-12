"""Deterministic price-time matching for one synchronous simulation."""

from dataclasses import dataclass
from itertools import count
from typing import Literal

from .order import Order, Side
from .order_book import OrderBook, PriceLevel
from .trace import ExecutionTrace, Fill
from .trade import Trade


@dataclass(frozen=True, slots=True)
class Snapshot:
    bids: tuple[PriceLevel, ...]  # Highest price first.
    asks: tuple[PriceLevel, ...]  # Lowest price first.
    last_trade_price: int | None


@dataclass(frozen=True, slots=True)
class SubmitResult:
    order: Order
    trades: tuple[Trade, ...]
    trace: ExecutionTrace

    @property
    def filled_quantity(self) -> int:
        return sum(fill.quantity for fill in self.trace.fills)

    @property
    def status(self) -> Literal["ACCEPTED", "PARTIALLY_FILLED", "FILLED", "UNFILLED"]:
        filled = self.filled_quantity
        if filled == self.order.quantity:
            return "FILLED"
        if filled:
            return "PARTIALLY_FILLED"
        return "ACCEPTED" if self.order.type == "limit" else "UNFILLED"


class Engine:
    """One empty book per instance. Call order breaks ties at the same price."""

    def __init__(self) -> None:
        self._book = OrderBook()
        self._seen_ids: set[str] = set()
        self._trade_numbers = count(1)
        self._last_trade_price: int | None = None

    def submit(self, order: Order) -> SubmitResult:
        if order.id in self._seen_ids:
            raise ValueError(f"duplicate order id: {order.id}")
        self._seen_ids.add(order.id)

        buying = order.side == "buy"
        opposite: Side = "sell" if buying else "buy"
        remaining = order.quantity
        trades: list[Trade] = []
        fills: list[Fill] = []
        while remaining:
            maker = self._book.best(opposite)
            if maker is None:
                break
            if order.price is not None and (
                (buying and maker.price > order.price) or
                (not buying and maker.price < order.price)
            ):
                break

            quantity = min(remaining, maker.remaining)
            self._book.reduce(maker, quantity)
            remaining -= quantity
            trades.append(Trade(
                id=f"trade-{next(self._trade_numbers)}",
                price=maker.price,
                quantity=quantity,
                buy_order_id=order.id if buying else maker.id,
                sell_order_id=maker.id if buying else order.id,
                timestamp=order.timestamp,
            ))
            fills.append(Fill(maker.id, maker.price, quantity, len(fills) + 1))
            self._last_trade_price = maker.price

        if remaining and order.type == "limit":
            self._book.rest(order, remaining)
        return SubmitResult(order, tuple(trades), ExecutionTrace(order, tuple(fills)))

    def cancel(self, order_id: str) -> bool:
        """Cancel the open remainder. Return False for unknown or closed orders."""
        return self._book.cancel(order_id)

    def snapshot(self, depth: int) -> Snapshot:
        """Return up to depth live levels per side and the last execution price."""
        if type(depth) is not int or depth < 0:
            raise ValueError("depth must be a nonnegative integer")
        return Snapshot(
            self._book.levels("buy", depth),
            self._book.levels("sell", depth),
            self._last_trade_price,
        )
