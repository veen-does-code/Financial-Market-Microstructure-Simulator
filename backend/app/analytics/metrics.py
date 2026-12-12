"""Market and per-order metrics (owner: M2). Pure functions. Definitions are fixed and
shown in the UI:
  reference price = mid at order arrival (fallback: last trade price)
  slippage        = how much worse than the reference you paid (BUY: avg - ref, SELL: ref - avg)
  spread cost     = the part of slippage from crossing the spread at all (half the spread)
  depth cost      = the rest, from walking up the book
  impact          = mid 5 simulation ticks after the order minus the reference, signed by side
All prices are in ticks. Convert to display strings at the API boundary only."""
from __future__ import annotations

from dataclasses import dataclass, replace

from app.simulation.engine_types import BUY, ExecutionTrace, Snapshot, Trade

VWAP_WINDOW_TICKS = 50
IMPACT_WINDOW_TICKS = 5


@dataclass(frozen=True)
class MarketMetrics:
    sim_tick: int
    best_bid: int | None
    best_ask: int | None
    mid: float | None
    spread: int | None
    spread_bps: float | None
    depth_bid_top5: int
    depth_ask_top5: int
    imbalance: float | None
    last_trade_price: int | None
    vwap_window: float | None
    volume_window: int


@dataclass(frozen=True)
class OrderMetrics:
    taker_order_id: str
    side: str
    requested_qty: int
    filled_qty: int
    unfilled_qty: int
    reference_price: float | None
    avg_fill_price: float | None
    slippage_ticks: float | None
    slippage_bps: float | None
    spread_cost_ticks: float | None
    depth_cost_ticks: float | None
    levels_consumed: int
    impact_ticks_5: float | None = None


def _exact_mid(bid: int | None, ask: int | None, fallback: float | None) -> float | None:
    """Engines may floor the mid to a whole tick; recompute it so half-ticks are kept."""
    return (bid + ask) / 2 if bid is not None and ask is not None else fallback


def market_metrics(snapshot: Snapshot, recent_trades: list[Trade]) -> MarketMetrics:
    mid = _exact_mid(snapshot.best_bid, snapshot.best_ask, snapshot.mid)
    spread = snapshot.spread
    bid_d = sum(l.quantity for l in snapshot.bids[:5])
    ask_d = sum(l.quantity for l in snapshot.asks[:5])
    window = [t for t in recent_trades if t.sim_tick > snapshot.sim_tick - VWAP_WINDOW_TICKS]
    vol = sum(t.quantity for t in window)
    vwap = sum(t.price * t.quantity for t in window) / vol if vol else None
    return MarketMetrics(
        sim_tick=snapshot.sim_tick,
        best_bid=snapshot.best_bid, best_ask=snapshot.best_ask, mid=mid, spread=spread,
        spread_bps=(spread / mid * 10000) if spread is not None and mid else None,
        depth_bid_top5=bid_d, depth_ask_top5=ask_d,
        imbalance=((bid_d - ask_d) / (bid_d + ask_d)) if bid_d + ask_d else None,
        last_trade_price=snapshot.last_trade_price, vwap_window=vwap, volume_window=vol)


def order_metrics(trace: ExecutionTrace, last_trade_price: int | None = None) -> OrderMetrics:
    mid_before = _exact_mid(trace.best_bid_before, trace.best_ask_before, trace.mid_before)
    ref = mid_before if mid_before is not None else (
        float(last_trade_price) if last_trade_price is not None else None)
    avg = trace.avg_price if trace.filled_qty else None
    slip = spread_cost = depth_cost = slip_bps = None
    if avg is not None and ref is not None:
        buy = trace.side == BUY
        slip = (avg - ref) if buy else (ref - avg)
        slip_bps = slip / ref * 10000 if ref else None
        if mid_before is not None:
            edge = trace.best_ask_before if buy else trace.best_bid_before
            if edge is not None:
                spread_cost = (edge - mid_before) if buy else (mid_before - edge)
                depth_cost = slip - spread_cost
    return OrderMetrics(
        taker_order_id=trace.taker_order_id, side=trace.side,
        requested_qty=trace.requested_qty, filled_qty=trace.filled_qty,
        unfilled_qty=trace.unfilled_qty, reference_price=ref, avg_fill_price=avg,
        slippage_ticks=slip, slippage_bps=slip_bps, spread_cost_ticks=spread_cost,
        depth_cost_ticks=depth_cost, levels_consumed=trace.levels_consumed)


def update_impact(m: OrderMetrics, mid_after_5: float | None) -> OrderMetrics:
    if mid_after_5 is None or m.reference_price is None:
        return m
    move = mid_after_5 - m.reference_price
    return replace(m, impact_ticks_5=move if m.side == BUY else -move)
