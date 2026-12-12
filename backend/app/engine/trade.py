"""A trade records both counterparties and the incoming order's timestamp."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Trade:
    id: str
    price: int
    quantity: int
    buy_order_id: str
    sell_order_id: str
    timestamp: int
