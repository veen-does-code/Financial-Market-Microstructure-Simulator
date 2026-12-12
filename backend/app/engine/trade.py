"""Trades record the incoming (taker) and resting (maker) order IDs."""

from dataclasses import dataclass

from .order import Side, positive_int


@dataclass(frozen=True, slots=True)
class Trade:
    id: str
    seq: int
    sim_tick: int
    price: int
    quantity: int
    taker_order_id: str
    maker_order_id: str
    taker_side: Side

    def __post_init__(self) -> None:
        if not positive_int(self.price) or not positive_int(self.quantity):
            raise ValueError("trade price and quantity must be positive integers")
