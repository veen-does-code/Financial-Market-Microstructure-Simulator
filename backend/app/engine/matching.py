"""Synchronous engine interface with deterministic fixtures for issue #1."""

from dataclasses import dataclass
from typing import Literal

from .order import Order
from .trace import ExecutionTrace, Fill
from .trade import Trade


@dataclass(frozen=True, slots=True)
class PriceLevel:
    price: int
    quantity: int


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
    """Create one instance per simulation. This stub uses a fixed two-sided book."""

    def submit(self, order: Order) -> SubmitResult:
        buying = order.side == "buy"
        price = 101 if buying else 99
        if order.price is not None and (
            (buying and order.price < price) or (not buying and order.price > price)
        ):
            return SubmitResult(order, (), ExecutionTrace(order, ()))

        resting_id = "stub-ask" if buying else "stub-bid"
        quantity = min(order.quantity, 2)
        trade = Trade(
            id="stub-trade", price=price, quantity=quantity,
            buy_order_id=order.id if buying else resting_id,
            sell_order_id=resting_id if buying else order.id,
            timestamp=order.timestamp,
        )
        fill = Fill(resting_id, price, quantity, 1)
        return SubmitResult(order, (trade,), ExecutionTrace(order, (fill,)))

    def cancel(self, order_id: str) -> bool:
        """Return True for a cancellable order."""
        return order_id in ("stub-bid", "stub-ask")

    def snapshot(self, depth: int) -> Snapshot:
        """Return at most depth aggregated levels per side; zero requests prices only."""
        if type(depth) is not int or depth < 0:
            raise ValueError("depth must be a nonnegative integer")
        return Snapshot((PriceLevel(99, 2),)[:depth], (PriceLevel(101, 2),)[:depth], 100)
