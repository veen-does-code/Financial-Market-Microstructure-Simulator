"""Arrival quotes and one ordered depth observation per execution."""

from dataclasses import dataclass

from .order import Side, positive_int


@dataclass(frozen=True, slots=True)
class TraceFill:
    step: int
    maker_order_id: str
    price: int
    quantity: int
    level_depth_before: int
    level_depth_after: int

    def __post_init__(self) -> None:
        if not positive_int(self.price) or not positive_int(self.quantity):
            raise ValueError("fill price and quantity must be positive integers")


@dataclass(frozen=True, slots=True)
class ExecutionTrace:
    taker_order_id: str
    side: Side
    requested_qty: int
    filled_qty: int
    unfilled_qty: int
    best_bid_before: int | None
    best_ask_before: int | None
    mid_before: int | None
    fills: list[TraceFill]
    avg_price: float | None
    levels_consumed: int
