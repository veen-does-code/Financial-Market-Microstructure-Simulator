"""Deterministic execution summaries using M1 fills and M2's supplied metrics."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from app.engine.order import TICK_SIZE
from app.engine.trace import ExecutionTrace


class OrderMetrics(Protocol):
    """Read-only subset of M2's metrics, independent of its release."""

    @property
    def avg_fill_price(self) -> float | None: ...

    @property
    def reference_price(self) -> float | None: ...

    @property
    def slippage_ticks(self) -> float | None: ...

    @property
    def slippage_bps(self) -> float | None: ...

    @property
    def spread_cost_ticks(self) -> float | None: ...

    @property
    def depth_cost_ticks(self) -> float | None: ...

    @property
    def impact_ticks_5(self) -> float | None: ...


@dataclass(frozen=True)
class Explanation:
    order_id: str
    text: str
    narrated: str | None
    numbers: dict[str, str]


def explain(trace: ExecutionTrace, om: OrderMetrics) -> Explanation:
    """Record each display value under its field name or zero-based fill path."""
    numbers: dict[str, str] = {}

    def display(key: str, value: str) -> str:
        numbers[key] = value
        return value

    def price(key: str, ticks: float | None) -> str:
        if ticks is None:
            return "unavailable"
        return display(key, f"₹{Decimal(str(ticks)) * TICK_SIZE:.2f}")

    parts = [
        f"{trace.side} order filled {display('filled_qty', str(trace.filled_qty))} "
        f"of {display('requested_qty', str(trace.requested_qty))} units."
    ]
    if trace.unfilled_qty:
        parts.append(f"Unfilled quantity: {display('unfilled_qty', str(trace.unfilled_qty))}.")

    fills = []
    for index, fill in enumerate(trace.fills):
        qty = display(f"fills[{index}].quantity", str(fill.quantity))
        amount = price(f"fills[{index}].price", fill.price)
        fills.append(f"{qty} at {amount}")
    if fills:
        parts.append("Fills: " + ", then ".join(fills) + ".")

    parts.append(f"Average fill price: {price('avg_fill_price', om.avg_fill_price)}.")
    parts.append(f"Reference price: {price('reference_price', om.reference_price)}.")
    slip = price("slippage_ticks", om.slippage_ticks)
    if om.slippage_bps is not None:
        bps = display("slippage_bps", f"{om.slippage_bps:.2f} bps")
        slip += f" ({bps})"
    parts.append(f"Slippage: {slip}.")
    parts.append(f"Spread cost: {price('spread_cost_ticks', om.spread_cost_ticks)}.")
    parts.append(f"Depth cost: {price('depth_cost_ticks', om.depth_cost_ticks)}.")
    parts.append(f"Five-tick impact: {price('impact_ticks_5', om.impact_ticks_5)}.")
    return Explanation(trace.taker_order_id, " ".join(parts), None, numbers)
