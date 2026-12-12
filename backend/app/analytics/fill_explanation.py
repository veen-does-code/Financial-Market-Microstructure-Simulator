"""Turn an initial taker trace and M2 measurement into one REST/WS payload."""

from dataclasses import asdict, dataclass
from decimal import Decimal
from typing import Literal

from app.analytics.explain import explain
from app.analytics.metrics import OrderMetrics
from app.engine import ExecutionTrace, TICK_SIZE


@dataclass(frozen=True)
class FillExplanation:
    order_id: str
    text: str
    narrated: str | None
    numbers: dict[str, str]
    order_metrics: dict[str, str | int | float | None]
    impact_status: Literal["pending", "available", "unavailable"]


def describe_fill(trace: ExecutionTrace, metrics: OrderMetrics, *, pending: bool) -> FillExplanation:
    if trace.taker_order_id != metrics.taker_order_id:
        raise ValueError("Trace and metrics must refer to the same order")
    result = explain(trace, metrics)
    # Absolute prices cross the wire as decimal strings. Fields explicitly
    # suffixed with ticks or bps retain M2's units, including fractional ticks.
    payload = asdict(metrics)
    for key in ("reference_price", "avg_fill_price"):
        if payload[key] is not None:
            payload[key] = format(Decimal(str(payload[key])) * TICK_SIZE, "f")
    status = "available" if metrics.impact_ticks_5 is not None else (
        "pending" if pending else "unavailable"
    )
    text = result.text
    if status == "pending":
        text = text.replace("Five-tick impact: unavailable.", "Five-tick impact: pending.")
    if trace.unfilled_qty:
        text = "At submission: " + text
    return FillExplanation(result.order_id, text, result.narrated, result.numbers, payload, status)
