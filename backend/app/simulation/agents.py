"""Trading agents (owner: M2). Agents only produce actions; the Simulation submits them
through engine.submit / engine.cancel. Agents never touch the book."""
from __future__ import annotations

import math
import random
from collections import deque
from dataclasses import dataclass

from .config import MakerConfig, MomentumConfig, NoiseConfig, SimConfig
from .engine_types import BUY, LIMIT, MARKET, SELL, NewOrder, Snapshot, SubmitResult, Trade


@dataclass
class MakerMods:
    """Temporary changes to the market maker's behaviour (set by scenarios). Defaults = normal."""
    size_mult: float = 1.0
    spread_mult: float = 1.0
    max_levels: int | None = None
    anchor_shift: float = 0.0       # ticks added to the level the maker pulls price toward
    reversion_mult: float = 1.0
    inventory_limit: int | None = None   # lower limit = risk-off (set by the crash scenario)


@dataclass
class NoiseMods:
    buy_prob: float = 0.5
    rate_mult: float = 1.0
    market_prob: float | None = None   # overrides NoiseConfig.market_prob when set
    offset_mult: float = 1.0           # >1 places passive limit orders further from the price


@dataclass
class CancelAction:
    order_id: str


Action = NewOrder | CancelAction


@dataclass
class MarketView:
    tick: int
    snapshot: Snapshot
    recent_trades: list[Trade]
    start_price: int

    @property
    def reference(self) -> float:
        s = self.snapshot
        if s.last_trade_price is not None:
            return float(s.last_trade_price)
        if s.mid is not None:
            return s.mid
        return float(self.start_price)

    @property
    def mid_or_ref(self) -> float:
        return self.snapshot.mid if self.snapshot.mid is not None else self.reference


def poisson(rng: random.Random, lam: float) -> int:
    limit, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


class Agent:
    name: str

    def __init__(self, name: str, rng: random.Random):
        self.name = name
        self.rng = rng
        self.live: dict[str, int] = {}        # resting order id -> remaining qty
        self.placed_at: dict[str, int] = {}   # resting order id -> tick placed
        self.inventory = 0                    # net units bought minus sold

    def act(self, view: MarketView) -> list[Action]:
        return []

    # -- callbacks from the Simulation ----------------------------------
    def on_resting(self, result: SubmitResult, tick: int) -> None:
        o = result.order
        self.live[o.id] = o.quantity - o.filled_qty - o.cancelled_qty
        self.placed_at[o.id] = tick

    def on_cancel(self, order_id: str) -> None:
        self.live.pop(order_id, None)
        self.placed_at.pop(order_id, None)

    def on_fill(self, order_id: str, side: str, price: int, qty: int) -> None:
        self.inventory += qty if side == BUY else -qty
        if order_id in self.live:
            self.live[order_id] -= qty
            if self.live[order_id] <= 0:
                self.on_cancel(order_id)


class NoiseTrader(Agent):
    """Random flow. Mix of passive limits near the price, some marketable, some market."""

    def __init__(self, name: str, rng: random.Random, cfg: NoiseConfig):
        super().__init__(name, rng)
        self.cfg = cfg
        self.mods = NoiseMods()

    def act(self, view: MarketView) -> list[Action]:
        c, actions = self.cfg, []
        for oid, t0 in list(self.placed_at.items()):
            if view.tick - t0 > c.ttl_ticks:
                actions.append(CancelAction(oid))
        ref = view.mid_or_ref
        for _ in range(poisson(self.rng, c.rate_per_tick * self.mods.rate_mult)):
            side = BUY if self.rng.random() < self.mods.buy_prob else SELL
            qty = self.rng.randint(1, c.max_qty)
            mp = c.market_prob if self.mods.market_prob is None else self.mods.market_prob
            if self.rng.random() < mp:
                actions.append(NewOrder(self.name, side, MARKET, qty, None, view.tick))
                continue
            off = self.rng.randint(-c.cross_ticks, c.max_offset)
            if off > 0:
                off = round(off * self.mods.offset_mult)
            price = round(ref - off) if side == BUY else round(ref + off)
            actions.append(NewOrder(self.name, side, LIMIT, qty, max(1, price), view.tick))
        return actions


class MarketMaker(Agent):
    """Quotes several levels each side around a reference price, shifts quotes against its
    inventory, and stops adding to a side once inventory hits the limit."""

    def __init__(self, name: str, rng: random.Random, cfg: MakerConfig):
        super().__init__(name, rng)
        self.cfg = cfg
        self.mods = MakerMods()
        self.fair: float | None = None   # own fair-value estimate; skew moves quotes, not this

    def act(self, view: MarketView) -> list[Action]:
        c, m = self.cfg, self.mods
        actions: list[Action] = [CancelAction(oid) for oid in list(self.live)]
        if self.fair is None:
            self.fair = float(view.start_price)
        last = view.snapshot.last_trade_price
        if last is not None:
            self.fair += c.track * (last - self.fair)
        pull = min(1.0, c.reversion * m.reversion_mult)
        self.fair += pull * (view.start_price + m.anchor_shift - self.fair)
        ref = self.fair
        shift = c.skew_per_100 * self.inventory / 100.0
        size = max(1, round(c.size_per_level * m.size_mult))
        token = max(1, size // 8)          # size of the quote on a side that is at its limit
        limit = c.max_inventory if m.inventory_limit is None else m.inventory_limit
        levels = c.levels if m.max_levels is None else min(c.levels, m.max_levels)
        for lvl in range(levels):
            off = (c.half_spread + lvl * c.level_step) * m.spread_mult
            bid_off = off if self.inventory < limit else off * 2     # at the limit: small and wide,
            ask_off = off if self.inventory > -limit else off * 2    # never absent (book stays two-sided)
            bid = max(1, round(ref - bid_off - shift))
            ask = max(2, round(ref + ask_off - shift))
            if ask <= bid:
                ask = bid + 1
            actions.append(NewOrder(self.name, BUY, LIMIT,
                                    size if self.inventory < limit else token, bid, view.tick))
            actions.append(NewOrder(self.name, SELL, LIMIT,
                                    size if self.inventory > -limit else token, ask, view.tick))
        return actions


class MomentumTrader(Agent):
    """Buys after a rise, sells after a fall, with a cooldown. Cuttable if time is short."""

    def __init__(self, name: str, rng: random.Random, cfg: MomentumConfig):
        super().__init__(name, rng)
        self.cfg = cfg
        self.history: deque[float] = deque(maxlen=cfg.window)
        self.cool = 0

    def act(self, view: MarketView) -> list[Action]:
        c = self.cfg
        self.history.append(view.reference)
        if self.cool > 0:
            self.cool -= 1
            return []
        if len(self.history) < c.window:
            return []
        move = self.history[-1] - self.history[0]
        if abs(move) < c.threshold:
            return []
        self.cool = c.cooldown
        side = BUY if move > 0 else SELL
        return [NewOrder(self.name, side, MARKET, c.qty, None, view.tick)]


def default_agents(cfg: SimConfig) -> list[Agent]:
    """Each agent gets its own RNG derived from the seed, so adding or reordering agents
    does not change the other agents' random streams."""
    def rng(name: str) -> random.Random:
        return random.Random(f"{cfg.seed}:{name}")

    agents: list[Agent] = []
    for i in range(cfg.maker.count):
        n = f"maker-{i + 1}"
        agents.append(MarketMaker(n, rng(n), cfg.maker))
    for i in range(cfg.noise.count):
        n = f"noise-{i + 1}"
        agents.append(NoiseTrader(n, rng(n), cfg.noise))
    for i in range(cfg.momentum.count):
        n = f"momentum-{i + 1}"
        agents.append(MomentumTrader(n, rng(n), cfg.momentum))
    return agents
