"""All tunable simulation parameters in one place (owner: M2). Prices are integer ticks
(1 tick = 0.01, so 10000 = 100.00)."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class NoiseConfig:
    count: int = 3                 # number of noise traders
    rate_per_tick: float = 0.6     # mean orders per trader per tick (Poisson)
    market_prob: float = 0.25      # share of orders that are market orders
    max_qty: int = 8
    max_offset: int = 12           # limit orders sit up to this many ticks from reference
    cross_ticks: int = 2           # limit orders may be placed this far on the wrong side
    ttl_ticks: int = 40            # cancel own resting orders older than this


@dataclass
class MakerConfig:
    count: int = 1
    half_spread: int = 5           # ticks from reference to the inner quote
    levels: int = 4
    level_step: int = 4            # extra ticks per outer level
    size_per_level: int = 40
    max_inventory: int = 400       # stop quoting the side that would increase risk
    skew_per_100: float = 2.0      # shift both quotes this many ticks per 100 units of inventory
    reversion: float = 0.03        # pull of the reference price toward start_price per tick


@dataclass
class MomentumConfig:
    count: int = 1
    window: int = 20               # ticks of price history compared
    threshold: int = 25            # ticks of move needed to trigger
    qty: int = 5
    cooldown: int = 10


@dataclass
class SimConfig:
    seed: int = 42
    start_price: int = 10000
    ticks_per_second: int = 10     # for the UI; one simulation tick = 100 ms
    view_depth: int = 5
    trade_window: int = 200        # recent trades kept for agents and metrics
    seed_levels: int = 10          # liquidity floor placed at reset (owner "seed")
    seed_qty: int = 60
    seed_step: int = 3
    noise: NoiseConfig = field(default_factory=NoiseConfig)
    maker: MakerConfig = field(default_factory=MakerConfig)
    momentum: MomentumConfig = field(default_factory=MomentumConfig)
