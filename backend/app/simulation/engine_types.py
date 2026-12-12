"""Engine types as M2 codes against them (docs/contracts.md, v2).

When M1's engine lands, every name below comes from `app.engine`. Until then (or if any
name is still missing there) the local copies keep M2 unblocked. Delete the fallback block
once `USING_REAL_ENGINE` is True in CI.
"""
from __future__ import annotations

try:  # all-or-nothing: never mix real and fallback types
    from app.engine import (  # type: ignore[attr-defined]
        BookLevel, CancelResult, ExecutionTrace, NewOrder, Order, Snapshot,
        SubmitResult, Trade, TraceFill,
    )
    USING_REAL_ENGINE = True
except ImportError:
    USING_REAL_ENGINE = False
    from dataclasses import dataclass, field

    @dataclass
    class NewOrder:
        owner: str
        side: str            # "BUY" | "SELL"
        type: str            # "LIMIT" | "MARKET"
        quantity: int
        price: int | None
        sim_tick: int

    @dataclass
    class Order:
        id: str
        seq: int
        sim_tick: int
        owner: str
        side: str
        type: str
        quantity: int
        price: int | None
        filled_qty: int = 0
        status: str = "OPEN"     # OPEN PARTIALLY_FILLED FILLED CANCELLED REJECTED
        cancelled_qty: int = 0

        @property
        def remaining(self) -> int:
            return self.quantity - self.filled_qty - self.cancelled_qty

    @dataclass
    class Trade:
        id: str
        seq: int
        sim_tick: int
        price: int
        quantity: int
        taker_order_id: str
        maker_order_id: str
        taker_side: str

    @dataclass
    class TraceFill:
        step: int
        maker_order_id: str
        price: int
        quantity: int
        level_depth_before: int
        level_depth_after: int

    @dataclass
    class ExecutionTrace:
        taker_order_id: str
        side: str
        requested_qty: int
        filled_qty: int
        unfilled_qty: int
        best_bid_before: int | None
        best_ask_before: int | None
        mid_before: float | None
        fills: list[TraceFill] = field(default_factory=list)
        avg_price: float | None = None
        levels_consumed: int = 0

    @dataclass
    class SubmitResult:
        order: Order
        trades: list[Trade]
        trace: ExecutionTrace
        rejected: str | None = None

    @dataclass
    class CancelResult:
        order: Order | None
        cancelled_qty: int
        rejected: str | None = None

    @dataclass
    class BookLevel:
        price: int
        quantity: int
        order_count: int

    @dataclass
    class Snapshot:
        sim_tick: int
        bids: list[BookLevel]
        asks: list[BookLevel]
        best_bid: int | None
        best_ask: int | None
        mid: float | None
        last_trade_price: int | None
        spread: int | None

BUY, SELL = "BUY", "SELL"
LIMIT, MARKET = "LIMIT", "MARKET"
OPEN, PARTIALLY_FILLED, FILLED, CANCELLED, REJECTED = (
    "OPEN", "PARTIALLY_FILLED", "FILLED", "CANCELLED", "REJECTED")

__all__ = ["BookLevel", "CancelResult", "ExecutionTrace", "NewOrder", "Order", "Snapshot",
           "SubmitResult", "Trade", "TraceFill", "USING_REAL_ENGINE",
           "BUY", "SELL", "LIMIT", "MARKET", "OPEN", "PARTIALLY_FILLED", "FILLED",
           "CANCELLED", "REJECTED"]
