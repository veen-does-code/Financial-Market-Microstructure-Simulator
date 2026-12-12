"""Recorded execution data for metrics and explanations."""

from dataclasses import dataclass

from .order import Order


@dataclass(frozen=True, slots=True)
class Fill:
    resting_order_id: str
    price: int
    quantity: int
    sequence: int  # One-based within this incoming order.


@dataclass(frozen=True, slots=True)
class ExecutionTrace:
    order: Order
    fills: tuple[Fill, ...]
