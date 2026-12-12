"""Seeded tick clock and simulation loop (owner: M2).

The engine is injected, so the same loop runs on M1's real engine or the sandbox stand-in.
Everything is synchronous and deterministic for a given seed.

What the API layer uses:
  sim.step()                      -> StepResult (results, trades, scenario_events, impact_updates)
  sim.submit_external(order)      -> SubmitResult (user orders; same engine call as agents)
  sim.start_scenario(name)        -> list[ScenarioEvent]  (STARTED, plus ENDED if it replaced one)
  sim.scenario_status()           -> dict | None
  sim.get_order_metrics(order_id) -> OrderMetrics | None  (impact filled in after 5 ticks)
"""
from __future__ import annotations

from collections import OrderedDict, deque
from dataclasses import dataclass, field

from app.analytics.metrics import IMPACT_WINDOW_TICKS, OrderMetrics, order_metrics, update_impact

from .agents import Agent, CancelAction, MarketView, default_agents
from .config import SimConfig
from .engine_types import (BUY, LIMIT, OPEN, PARTIALLY_FILLED, SELL, NewOrder,
                           SubmitResult, Trade)
from .scenarios import ScenarioEvent, ScenarioManager

SEED_OWNER = "seed"
TRACKED_OWNERS = ("user",)         # whose orders get per-order metrics and impact tracking
METRICS_KEPT = 500


@dataclass
class StepResult:
    tick: int
    results: list[SubmitResult] = field(default_factory=list)
    trades: list[Trade] = field(default_factory=list)
    cancels: int = 0
    scenario_events: list[ScenarioEvent] = field(default_factory=list)
    impact_updates: list[OrderMetrics] = field(default_factory=list)


def seed_orders(cfg: SimConfig) -> list[NewOrder]:
    """Liquidity floor so the book is never empty at start."""
    out: list[NewOrder] = []
    for i in range(cfg.seed_levels):
        off = cfg.maker.half_spread + 2 + i * cfg.seed_step
        out.append(NewOrder(SEED_OWNER, BUY, LIMIT, cfg.seed_qty, cfg.start_price - off, 0))
        out.append(NewOrder(SEED_OWNER, SELL, LIMIT, cfg.seed_qty, cfg.start_price + off, 0))
    return out


def _exact_mid(snap) -> float | None:
    if snap.best_bid is not None and snap.best_ask is not None:
        return (snap.best_bid + snap.best_ask) / 2
    return float(snap.last_trade_price) if snap.last_trade_price is not None else None


class Simulation:
    def __init__(self, engine, config: SimConfig | None = None,
                 agents: list[Agent] | None = None):
        self.engine = engine
        self.cfg = config or SimConfig()
        self._custom_agents = agents
        self.scenarios = ScenarioManager(self.cfg)
        self.reset()

    def reset(self, seed: int | None = None) -> None:
        if seed is not None:
            self.cfg.seed = seed
        self.tick = 0
        self.agents = self._custom_agents or default_agents(self.cfg)
        self.scenarios.reset(self.agents)
        self.recent_trades: deque[Trade] = deque(maxlen=self.cfg.trade_window)
        self._owners: dict[str, Agent] = {}
        self._order_metrics: OrderedDict[str, OrderMetrics] = OrderedDict()
        self._impact_due: list[tuple[int, str]] = []
        self.engine.reset(seed_orders(self.cfg))

    # -- scenarios -----------------------------------------------------------
    def start_scenario(self, name, direction: int | None = None) -> list[ScenarioEvent]:
        """Start a scenario now. Raises ValueError for an unknown name."""
        return self.scenarios.start(name, self.tick, self.agents, direction)

    def scenario_status(self) -> dict | None:
        return self.scenarios.status(self.tick)

    # -- per-order metrics ----------------------------------------------------
    def get_order_metrics(self, order_id: str) -> OrderMetrics | None:
        return self._order_metrics.get(order_id)

    def _remember(self, om: OrderMetrics) -> None:
        self._order_metrics[om.taker_order_id] = om
        self._order_metrics.move_to_end(om.taker_order_id)
        while len(self._order_metrics) > METRICS_KEPT:
            self._order_metrics.popitem(last=False)

    def _settle_impact(self, out: StepResult) -> None:
        if not self._impact_due:
            return
        mid = None
        keep = []
        for due, oid in self._impact_due:
            if due > self.tick:
                keep.append((due, oid))
                continue
            if mid is None:
                mid = _exact_mid(self.engine.snapshot(1))
            om = self._order_metrics.get(oid)
            if om is None:
                continue
            om = update_impact(om, mid)
            self._remember(om)
            out.impact_updates.append(om)
        self._impact_due = keep

    # -- order flow -------------------------------------------------------------
    def _view(self) -> MarketView:
        return MarketView(self.tick, self.engine.snapshot(self.cfg.view_depth),
                          list(self.recent_trades), self.cfg.start_price)

    def _route_fills(self, res: SubmitResult, taker: Agent | None) -> None:
        self.recent_trades.extend(res.trades)
        for t in res.trades:
            maker_side = SELL if t.taker_side == BUY else BUY
            mk = self._owners.get(t.maker_order_id)
            if mk:
                mk.on_fill(t.maker_order_id, maker_side, t.price, t.quantity)
            if taker:
                taker.on_fill(res.order.id, res.order.side, t.price, t.quantity)

    def submit_external(self, order: NewOrder) -> SubmitResult:
        """Entry point for non-agent orders (the user). Same engine call as the agents.
        Tracked owners get order metrics now and their 5-tick impact later."""
        last_before = self.engine.snapshot(1).last_trade_price
        res = self.engine.submit(order)
        self._route_fills(res, None)
        if order.owner in TRACKED_OWNERS and res.trace.filled_qty > 0:
            om = order_metrics(res.trace, last_before)
            self._remember(om)
            self._impact_due.append((self.tick + IMPACT_WINDOW_TICKS, om.taker_order_id))
        return res

    def _submit_for(self, agent: Agent | None, order: NewOrder, out: StepResult) -> None:
        res = self.engine.submit(order)
        out.results.append(res)
        out.trades.extend(res.trades)
        o = res.order
        if agent and o.type == LIMIT and o.status in (OPEN, PARTIALLY_FILLED):
            self._owners[o.id] = agent
            agent.on_resting(res, self.tick)
        self._route_fills(res, agent)

    def step(self) -> StepResult:
        self.tick += 1
        out = StepResult(self.tick)
        forced, events = self.scenarios.on_tick(self.tick, self.agents)
        out.scenario_events.extend(events)
        for order in forced:                       # scenario-owned orders go in first
            self._submit_for(None, order, out)
        for agent in self.agents:
            for action in agent.act(self._view()):
                if isinstance(action, CancelAction):
                    self.engine.cancel(action.order_id)
                    agent.on_cancel(action.order_id)
                    self._owners.pop(action.order_id, None)
                    out.cancels += 1
                else:
                    self._submit_for(agent, action, out)
        self._settle_impact(out)
        return out

    def run(self, ticks: int):
        for _ in range(ticks):
            yield self.step()
