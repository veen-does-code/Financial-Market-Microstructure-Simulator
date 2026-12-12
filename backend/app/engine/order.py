"""Orders use integer price ticks and simulation timestamps."""

from dataclasses import dataclass
from typing import Literal


Side = Literal["buy", "sell"]
OrderType = Literal["limit", "market"]


@dataclass(frozen=True, slots=True)
class Order:
    id: str
    side: Side
    type: OrderType
    quantity: int
    timestamp: int
    owner: str
    price: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("id must be a nonempty string")
        if not isinstance(self.owner, str) or not self.owner.strip():
            raise ValueError("owner must be a nonempty string")
        if self.side not in ("buy", "sell") or self.type not in ("limit", "market"):
            raise ValueError("expected buy/sell and limit/market")
        if type(self.quantity) is not int or self.quantity <= 0:
            raise ValueError("quantity must be a positive integer")
        if self.type == "limit" and type(self.price) is not int:
            raise ValueError("limit price must be integer ticks")
        if self.type == "market" and self.price is not None:
            raise ValueError("market orders have no limit price")
