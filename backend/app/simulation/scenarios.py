"""Market scenarios (owner: M2): liquidity drought, flash crash, news shock.

Scenarios never fake prices. They change how the market maker and noise traders behave
and, for the flash crash, send real market orders into the book from the "scenario" owner.
The API calls `Simulation.start_scenario(name)`; ENDED events arrive via StepResult.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from .agents import Agent, MakerMods, MarketMaker, NoiseMods, NoiseTrader
from .config import SimConfig
from .engine_types import MARKET, SELL, NewOrder

SCENARIO_OWNER = "scenario"
DROUGHT, CRASH, NEWS = "LIQUIDITY_DROUGHT", "FLASH_CRASH", "NEWS_SHOCK"
SCENARIO_NAMES = (DROUGHT, CRASH, NEWS)


@dataclass(frozen=True)
class ScenarioEvent:
    name: str
    state: str                 # "STARTED" or "ENDED"
    sim_tick: int
    ends_tick: int | None = None   # planned end, on STARTED


@dataclass
class _Active:
    name: str
    start: int
    end: int
    direction: int             # +1 or -1 (news shock only)


def normalize(name) -> str:
    n = str(getattr(name, "value", name)).upper()
    if n not in SCENARIO_NAMES:
        raise ValueError(f"unknown scenario {name!r}; expected one of {SCENARIO_NAMES}")
    return n


class ScenarioManager:
    def __init__(self, cfg: SimConfig):
        self.cfg = cfg
        self.active: _Active | None = None

    # -- control ---------------------------------------------------------
    def duration(self, name: str) -> int:
        sc = self.cfg.scenarios
        if name == DROUGHT:
            return sc.drought.duration_ticks
        if name == CRASH:
            return sc.crash.burst_ticks + sc.crash.recovery_ticks
        return sc.news.duration_ticks + sc.news.recovery_ticks

    def start(self, name, tick: int, agents: list[Agent], direction: int | None = None):
        name = normalize(name)
        events: list[ScenarioEvent] = []
        if self.active:                       # a new scenario replaces the running one
            events.append(self._end(tick, agents))
        if direction not in (1, -1):
            direction = random.Random(f"{self.cfg.seed}:news:{tick}").choice((1, -1))
        self.active = _Active(name, tick, tick + self.duration(name), direction)
        self._apply(tick, agents)
        events.append(ScenarioEvent(name, "STARTED", tick, self.active.end))
        return events

    def reset(self, agents: list[Agent]) -> None:
        self.active = None
        self._restore(agents)

    def status(self, tick: int) -> dict | None:
        a = self.active
        if a is None:
            return None
        return {"name": a.name, "started_tick": a.start, "ends_tick": a.end,
                "ticks_left": max(0, a.end - tick)}

    # -- per tick ----------------------------------------------------------
    def on_tick(self, tick: int, agents: list[Agent]):
        a = self.active
        if a is None:
            return [], []
        if tick >= a.end:
            return [], [self._end(tick, agents)]
        return self._apply(tick, agents), []

    # -- internals ---------------------------------------------------------
    def _end(self, tick: int, agents: list[Agent]) -> ScenarioEvent:
        a = self.active
        self.active = None
        self._restore(agents)
        return ScenarioEvent(a.name, "ENDED", tick)

    @staticmethod
    def _restore(agents: list[Agent]) -> None:
        for ag in agents:
            if isinstance(ag, MarketMaker):
                ag.mods = MakerMods()
            elif isinstance(ag, NoiseTrader):
                ag.mods = NoiseMods()

    @staticmethod
    def _set(agents: list[Agent], maker: MakerMods, noise: NoiseMods) -> None:
        for ag in agents:
            if isinstance(ag, MarketMaker):
                ag.mods = MakerMods(**vars(maker))
            elif isinstance(ag, NoiseTrader):
                ag.mods = NoiseMods(**vars(noise))

    def _apply(self, tick: int, agents: list[Agent]) -> list[NewOrder]:
        a, sc, e = self.active, self.cfg.scenarios, tick - self.active.start
        orders: list[NewOrder] = []
        if a.name == DROUGHT:
            c = sc.drought
            self._set(agents, MakerMods(c.size_mult, c.spread_mult, c.max_levels),
                      NoiseMods(rate_mult=c.noise_rate_mult, market_prob=c.noise_market_prob,
                                offset_mult=c.noise_offset_mult))
        elif a.name == CRASH:
            c = sc.crash
            if e <= c.burst_ticks:
                shift = -c.drop_ticks * e / c.burst_ticks
            else:
                shift = -c.drop_ticks * max(0.0, 1 - (e - c.burst_ticks) / c.recovery_ticks)
            in_burst = 1 <= e <= c.burst_ticks
            self._set(agents,
                      MakerMods(c.size_mult, c.spread_mult, None, shift, c.reversion_mult,
                                c.maker_inventory_limit),
                      NoiseMods(buy_prob=c.noise_buy_prob if in_burst else c.recovery_buy_prob))
            if in_burst:
                orders.append(NewOrder(SCENARIO_OWNER, SELL, MARKET, c.burst_qty, None, tick))
        else:
            c = sc.news
            if e <= c.duration_ticks:
                shift = a.direction * c.shift_ticks
            else:
                shift = a.direction * c.shift_ticks * max(0.0, 1 - (e - c.duration_ticks) / c.recovery_ticks)
            lean = e <= c.duration_ticks / 2
            self._set(agents,
                      MakerMods(c.size_mult, c.spread_mult, None, shift, c.reversion_mult),
                      NoiseMods(buy_prob=0.5 + a.direction * (c.noise_bias - 0.5) if lean else 0.5))
        return orders
