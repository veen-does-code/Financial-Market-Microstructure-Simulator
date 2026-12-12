"""Contract v2 order inputs, immutable order states and shared conventions."""

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum


TICK_SIZE = Decimal("0.01")


class Side(StrEnum):
    BUY = "BUY"
    SELL = "SELL"


class OrderType(StrEnum):
    LIMIT = "LIMIT"
    MARKET = "MARKET"


class OrderStatus(StrEnum):
    OPEN = "OPEN"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"


class RejectReason(StrEnum):
    INVALID_QUANTITY = "INVALID_QUANTITY"
    INVALID_PRICE = "INVALID_PRICE"
    UNKNOWN_ORDER = "UNKNOWN_ORDER"
    ALREADY_FINAL = "ALREADY_FINAL"
    NO_LIQUIDITY = "NO_LIQUIDITY"


def positive_int(value: object) -> bool:
    return type(value) is int and value > 0


@dataclass(frozen=True, slots=True)
class NewOrder:
    owner: str
    side: Side
    type: OrderType
    quantity: int
    price: int | None
    sim_tick: int

    def __post_init__(self) -> None:
        # The transport validates the request shape. Size and price are exchange
        # decisions, so submit() reports those through SubmitResult.rejected.
        object.__setattr__(self, "side", Side(self.side))
        object.__setattr__(self, "type", OrderType(self.type))
        if not isinstance(self.owner, str) or not self.owner.strip():
            raise ValueError("owner must be a nonempty string")
        if type(self.sim_tick) is not int or self.sim_tick < 0:
            raise ValueError("sim_tick must be a nonnegative integer")

    def rejection(self) -> RejectReason | None:
        if not positive_int(self.quantity):
            return RejectReason.INVALID_QUANTITY
        if self.type == OrderType.LIMIT and not positive_int(self.price):
            return RejectReason.INVALID_PRICE
        if self.type == OrderType.MARKET and self.price is not None:
            return RejectReason.INVALID_PRICE
        return None


@dataclass(frozen=True, slots=True)
class Order:
    id: str
    seq: int
    sim_tick: int
    owner: str
    side: Side
    type: OrderType
    quantity: int
    price: int | None
    filled_qty: int
    status: OrderStatus
    cancelled_qty: int

    @property
    def resting_qty(self) -> int:
        if self.type == OrderType.LIMIT and self.status in (OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED):
            return self.quantity - self.filled_qty - self.cancelled_qty
        return 0


@dataclass(frozen=True, slots=True)
class CancelResult:
    order: Order | None
    cancelled_qty: int
    rejected: RejectReason | None
