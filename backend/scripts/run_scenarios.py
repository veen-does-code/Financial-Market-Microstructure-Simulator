"""Scenario harness (owner: M2). Shows what each scenario does to the market, per seed.

  python scripts/run_scenarios.py --scenario FLASH_CRASH --seeds 5
  python scripts/run_scenarios.py --all --seeds 20          # robustness sweep
"""
from __future__ import annotations

import argparse
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.analytics.metrics import market_metrics  # noqa: E402
from app.simulation.clock import Simulation  # noqa: E402
from app.simulation.config import SimConfig  # noqa: E402
from app.simulation.engine_factory import make_engine  # noqa: E402
from app.simulation.scenarios import SCENARIO_NAMES  # noqa: E402

WARMUP = 600


def stats(rows):
    ok = [r for r in rows if r["spread"] is not None]
    return dict(spread=round(st.mean(r["spread"] for r in ok), 1) if ok else None,
                spread_max=max((r["spread"] for r in ok), default=None),
                depth=round(st.mean(r["depth"] for r in rows)),
                mid_min=min((r["mid"] for r in ok), default=None),
                mid_max=max((r["mid"] for r in ok), default=None),
                one_sided=sum(r["spread"] is None for r in rows))


def run(seed: int, name: str, cfg: SimConfig | None = None, after: int = 400):
    cfg = cfg or SimConfig.load(seed=seed)
    cfg.seed = seed
    sim = Simulation(make_engine(), cfg)
    rows = {"before": [], "during": [], "after": []}
    events = []
    for _ in range(WARMUP):
        sim.step()
    for _ in range(100):                      # baseline window
        sim.step()
        snap = sim.engine.snapshot(5)
        m = market_metrics(snap, list(sim.recent_trades))
        rows["before"].append(dict(spread=m.spread, mid=m.mid, depth=m.depth_bid_top5 + m.depth_ask_top5))
    base_mid = sim.engine.snapshot(1).mid or sim.cfg.start_price
    events += sim.start_scenario(name)
    total = sim.scenarios.duration(name)
    for i in range(total + after):
        r = sim.step()
        events += r.scenario_events
        snap = sim.engine.snapshot(5)
        m = market_metrics(snap, list(sim.recent_trades))
        row = dict(spread=m.spread, mid=m.mid, depth=m.depth_bid_top5 + m.depth_ask_top5)
        rows["during" if i < total else "after"].append(row)
    out = {k: stats(v) for k, v in rows.items()}
    out["base_mid"] = base_mid
    out["events"] = [(e.state, e.sim_tick) for e in events]
    last_after = rows["after"][-100:]
    out["recovered_mid"] = round(st.mean(r["mid"] for r in last_after if r["mid"] is not None), 1)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", choices=SCENARIO_NAMES)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--seeds", type=int, default=3)
    a = ap.parse_args()
    for name in (SCENARIO_NAMES if a.all or not a.scenario else (a.scenario,)):
        print(f"=== {name}")
        for s in range(a.seeds):
            r = run(s, name)
            print(f" seed {s}: base_mid={r['base_mid']} recovered={r['recovered_mid']}")
            for k in ("before", "during", "after"):
                print(f"   {k:6s}", r[k])
