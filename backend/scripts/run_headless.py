"""Headless tuning harness (owner: M2). Runs the simulation with no API or UI and prints
how the market behaves, so agent parameters can be tuned quickly.

  python scripts/run_headless.py --ticks 3000 --every 300
  python scripts/run_headless.py --ticks 3000 --seeds 20      # robustness sweep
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
from app.simulation.engine_types import USING_REAL_ENGINE  # noqa: E402
from app.simulation.engine_factory import make_engine  # noqa: E402


def run(seed: int, ticks: int, every: int = 0) -> dict:
    sim = Simulation(make_engine(), SimConfig.load(seed=seed))
    spreads, mids, one_sided, n_trades = [], [], 0, 0
    for r in sim.run(ticks):
        snap = sim.engine.snapshot(5)
        m = market_metrics(snap, list(sim.recent_trades))
        n_trades += len(r.trades)
        if m.spread is None:
            one_sided += 1
        else:
            spreads.append(m.spread)
            mids.append(m.mid)
        if every and r.tick % every == 0:
            print(f"t={r.tick:5d} mid={m.mid} spread={m.spread} depth={m.depth_bid_top5}/"
                  f"{m.depth_ask_top5} vwap={m.vwap_window and round(m.vwap_window, 1)} "
                  f"vol={m.volume_window}")
    makers = [a for a in sim.agents if a.name.startswith("maker")]
    return dict(seed=seed, spread_mean=st.mean(spreads) if spreads else None,
                spread_max=max(spreads) if spreads else None,
                one_sided=one_sided, mid_min=min(mids) if mids else None,
                mid_max=max(mids) if mids else None, trades=n_trades,
                maker_inv=[a.inventory for a in makers])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticks", type=int, default=3000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--seeds", type=int, default=0, help="sweep this many seeds")
    ap.add_argument("--every", type=int, default=300)
    a = ap.parse_args()
    print("real engine" if USING_REAL_ENGINE else "sandbox engine (contract v2 stand-in; real engine not found)")
    if a.seeds:
        for s in range(a.seeds):
            r = run(s, a.ticks)
            print({k: (round(v, 1) if isinstance(v, float) else v) for k, v in r.items()})
    else:
        print(run(a.seed, a.ticks, a.every))
