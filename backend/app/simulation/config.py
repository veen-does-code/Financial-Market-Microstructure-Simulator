"""All tunable simulation parameters in one place (owner: M2). Prices are integer ticks
(1 tick = 0.01, so 10000 = 100.00)."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

DEFAULT_PARAMS_FILE = Path(__file__).resolve().parents[2] / "fixtures" / "sim_params.json"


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
    reversion: float = 0.03        # pull of the fair value toward start_price per tick
    track: float = 0.15            # how fast the fair value follows the last trade price


@dataclass
class MomentumConfig:
    count: int = 1
    window: int = 20               # ticks of price history compared
    threshold: int = 25            # ticks of move needed to trigger
    qty: int = 5
    cooldown: int = 10


@dataclass
class DroughtConfig:
    duration_ticks: int = 300      # 30 s at 10 ticks per second
    size_mult: float = 0.15        # maker quotes this fraction of normal size
    spread_mult: float = 3.0       # and this many times wider
    max_levels: int = 2            # and only this many levels
    noise_rate_mult: float = 1.3   # more takers
    noise_market_prob: float = 0.55  # most of them market orders
    noise_offset_mult: float = 3.0   # and passive orders sit much further away


@dataclass
class CrashConfig:
    burst_ticks: int = 10          # ticks of forced selling
    burst_qty: int = 250           # market-sell size per burst tick
    drop_ticks: int = 200          # how far the maker re-prices downward (200 = 2.00)
    recovery_ticks: int = 150      # ticks to recover after the burst
    size_mult: float = 0.5
    spread_mult: float = 2.0
    reversion_mult: float = 6.0    # how fast the maker follows the new level
    noise_buy_prob: float = 0.35   # noise traders lean to selling during the burst
    maker_inventory_limit: int = 120  # risk-off: the maker stops catching the fall
    recovery_buy_prob: float = 0.62   # dip-buyers lean to buying while the price rebounds


@dataclass
class NewsConfig:
    shift_ticks: int = 120         # size of the repricing (120 = 1.20)
    duration_ticks: int = 200
    recovery_ticks: int = 100
    size_mult: float = 0.7
    spread_mult: float = 1.5
    reversion_mult: float = 6.0
    noise_bias: float = 0.7        # share of noise orders on the news side


@dataclass
class ScenarioConfig:
    drought: DroughtConfig = field(default_factory=DroughtConfig)
    crash: CrashConfig = field(default_factory=CrashConfig)
    news: NewsConfig = field(default_factory=NewsConfig)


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
    scenarios: ScenarioConfig = field(default_factory=ScenarioConfig)

    # -- saved parameter sets ------------------------------------------
    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "SimConfig":
        top = {f.name for f in fields(cls)} - {"noise", "maker", "momentum", "scenarios"}
        cfg = cls(**{k: v for k, v in d.items() if k in top})
        cfg.noise = NoiseConfig(**d.get("noise", {}))
        cfg.maker = MakerConfig(**d.get("maker", {}))
        cfg.momentum = MomentumConfig(**d.get("momentum", {}))
        sc = d.get("scenarios", {})
        cfg.scenarios = ScenarioConfig(DroughtConfig(**sc.get("drought", {})),
                                       CrashConfig(**sc.get("crash", {})),
                                       NewsConfig(**sc.get("news", {})))
        return cfg

    @classmethod
    def load(cls, path: str | Path = DEFAULT_PARAMS_FILE, seed: int | None = None) -> "SimConfig":
        """Load the saved demo parameters. Falls back to defaults if the file is missing."""
        p = Path(path)
        cfg = cls.from_dict(json.loads(p.read_text(encoding="utf-8"))) if p.exists() else cls()
        if seed is not None:
            cfg.seed = seed
        return cfg

    def save(self, path: str | Path = DEFAULT_PARAMS_FILE) -> None:
        Path(path).write_text(json.dumps(self.to_dict(), indent=2) + "\n", encoding="utf-8")
