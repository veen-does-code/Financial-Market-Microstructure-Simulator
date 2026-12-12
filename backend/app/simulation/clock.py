"""Seeded tick clock and simulation loop (owner: M2).

The engine is injected, so the same loop runs on SandboxEngine today and M1's real engine
later. Everything is synchronous and deterministic for a given seed."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from .agents import Agent, CancelAction, MarketView, default_agents
from .config import SimConfig
from .engine_types import (BUY, LIMIT, OPEN, PARTIALLY_FILLED, SELL, NewOrder,
                           SubmitResult, Trade)

SEED_OWNER = "seed"


@dataclass
class StepResult:
    tick: int
    results: list[SubmitResult] = field(default_factory=list)
    trades: list[Trade] = field(default_factory=list)
    cancels: int = 0


def seed_orders(cfg: SimConfig) -> list[NewOrder]:
    """Liquidity floor so the book is never empty at start."""
    out: list[NewOrder] = []
    for i in range(cfg.seed_levels):
        off = cfg.maker.half_spread + 2 + i * cfg.seed_step
        out.append(NewOrder(SEED_OWNER, BUY, LIMIT, cfg.seed_qty, cfg.start_price - off, 0))
        out.append(NewOrder(SEED_OWNER, SELL, LIMIT, cfg.seed_qty, cfg.start_price + off, 0))
    return out


class Simulation:
    def __init__(self, engine, config: SimConfig | None = None,
                 agents: list[Agent] | None = None):
        self.engine = engine
        self.cfg = config or SimConfig()
        self._custom_agents = agents
        self.reset()

    def reset(self, seed: int | None = None) -> None:
        if seed is not None:
            self.cfg.seed = seed
        self.tick = 0
        self.agents = self._custom_agents or default_agents(self.cfg)
        self.recent_trades: deque[Trade] = deque(maxlen=self.cfg.trade_window)
        self._owners: dict[str, Agent] = {}
        self.engine.reset(seed_orders(self.cfg))

    def _view(self) -> MarketView:
        return MarketView(self.tick, self.engine.snapshot(self.cfg.view_depth),
                          list(self.recent_trades), self.cfg.start_price)

    def submit_external(self, order: NewOrder) -> SubmitResult:
        """Entry point for non-agent orders (the user, scenarios). Same engine call."""
        res = self.engine.submit(order)
        self.recent_trades.extend(res.trades)
        for t in res.trades:
            agent = self._owners.get(t.maker_order_id)
            if agent:
                agent.on_fill(t.maker_order_id, SELL if t.taker_side == BUY else BUY,
                              t.price, t.quantity)
        return res

    def step(self) -> StepResult:
        self.tick += 1
        out = StepResult(self.tick)
        for agent in self.agents:
            for action in agent.act(self._view()):
                if isinstance(action, CancelAction):
                    self.engine.cancel(action.order_id)
                    agent.on_cancel(action.order_id)
                    self._owners.pop(action.order_id, None)
                    out.cancels += 1
                    continue
                res = self.engine.submit(action)
                out.results.append(res)
                out.trades.extend(res.trades)
                self.recent_trades.extend(res.trades)
                o = res.order
                if o.type == LIMIT and o.status in (OPEN, PARTIALLY_FILLED):
                    self._owners[o.id] = agent
                    agent.on_resting(res, self.tick)
                for t in res.trades:
                    maker_side = SELL if t.taker_side == BUY else BUY
                    mk = self._owners.get(t.maker_order_id)
                    if mk:
                        mk.on_fill(t.maker_order_id, maker_side, t.price, t.quantity)
                    agent.on_fill(o.id, o.side, t.price, t.quantity)
        return out

    def run(self, ticks: int):
        for _ in range(ticks):
            yield self.step()
