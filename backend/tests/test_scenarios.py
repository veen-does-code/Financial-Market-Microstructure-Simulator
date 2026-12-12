"""Scenario tests (owner: M2): liquidity drought, flash crash, news shock, and the saved
parameter file. Thresholds are set well inside the measured behaviour across 24 seeds."""
import pytest

from app.simulation.agents import MakerMods, NoiseMods
from app.simulation.clock import Simulation
from app.simulation.config import SimConfig
from app.simulation.engine_factory import make_engine
from app.simulation.scenarios import CRASH, DROUGHT, NEWS, SCENARIO_NAMES, SCENARIO_OWNER

WARM = 700


def warmed(seed=42):
    sim = Simulation(make_engine(), SimConfig(seed=seed))
    for _ in range(WARM):
        sim.step()
    return sim


def mid(sim):
    return sim.engine.snapshot(1).mid


def mean_spread(sim, ticks):
    vals = []
    for _ in range(ticks):
        sim.step()
        s = sim.engine.snapshot(1).spread
        if s is not None:
            vals.append(s)
    return sum(vals) / len(vals)


def test_unknown_scenario_is_rejected():
    with pytest.raises(ValueError):
        warmed().start_scenario("MELTDOWN")


def test_names_are_case_insensitive_and_accept_enums():
    from enum import StrEnum

    class N(StrEnum):
        X = "flash_crash"
    assert warmed().start_scenario(N.X)[0].name == CRASH


def test_started_and_ended_events_and_status():
    sim = warmed()
    ev = sim.start_scenario(DROUGHT)
    assert [(e.name, e.state) for e in ev] == [(DROUGHT, "STARTED")]
    assert ev[0].ends_tick == sim.tick + SimConfig().scenarios.drought.duration_ticks
    assert sim.scenario_status()["name"] == DROUGHT
    ended = []
    for _ in range(sim.cfg.scenarios.drought.duration_ticks + 5):
        ended += sim.step().scenario_events
    assert [(e.name, e.state) for e in ended] == [(DROUGHT, "ENDED")]
    assert sim.scenario_status() is None


def test_new_scenario_replaces_the_running_one():
    sim = warmed()
    sim.start_scenario(DROUGHT)
    ev = sim.start_scenario(NEWS)
    assert [(e.name, e.state) for e in ev] == [(DROUGHT, "ENDED"), (NEWS, "STARTED")]


def test_agent_modifiers_are_restored_after_every_scenario():
    for name in SCENARIO_NAMES:
        sim = warmed()
        sim.start_scenario(name)
        for _ in range(sim.scenarios.duration(name) + 3):
            sim.step()
        for ag in sim.agents:
            if hasattr(ag, "mods"):
                assert ag.mods in (MakerMods(), NoiseMods()), (name, ag.name)


def test_reset_clears_a_running_scenario():
    sim = warmed()
    sim.start_scenario(CRASH)
    sim.step()
    sim.reset()
    assert sim.scenario_status() is None
    assert all(ag.mods in (MakerMods(), NoiseMods()) for ag in sim.agents if hasattr(ag, "mods"))


def test_drought_widens_the_spread_a_lot_then_recovers():
    for seed in (42, 1, 2):
        sim = warmed(seed)
        before = mean_spread(sim, 100)
        sim.start_scenario(DROUGHT)
        during = mean_spread(sim, sim.cfg.scenarios.drought.duration_ticks)
        for _ in range(100):
            sim.step()
        after = mean_spread(sim, 100)
        assert during > 3 * before, (seed, before, during)
        assert after < 2 * before + 2, (seed, before, after)


def test_flash_crash_drops_then_recovers_and_uses_real_orders():
    for seed in (42, 3, 7):
        sim = warmed(seed)
        base = mid(sim)
        forced = 0
        sim.start_scenario(CRASH)
        low = base
        for i in range(1, 41):
            r = sim.step()
            forced += sum(1 for x in r.results if x.order.owner == SCENARIO_OWNER)
            m = mid(sim)
            if m is not None:
                low = min(low, m)
        assert forced == sim.cfg.scenarios.crash.burst_ticks     # only during the burst
        assert (base - low) / base > 0.012, (seed, base, low)     # at least a 1.2% drop
        for _ in range(360):
            sim.step()
        end = mid(sim)
        assert (base - end) < 0.5 * (base - low), (seed, base, low, end)   # recovered > half


def test_news_shock_moves_price_in_the_chosen_direction():
    for direction in (1, -1):
        sim = warmed()
        base = mid(sim)
        sim.start_scenario(NEWS, direction=direction)
        extreme = base
        for _ in range(150):
            sim.step()
            m = mid(sim)
            if m is not None:
                extreme = max(extreme, m) if direction == 1 else min(extreme, m)
        assert direction * (extreme - base) / base > 0.006, (direction, base, extreme)


def test_news_direction_is_deterministic_for_a_seed():
    a, b = warmed(), warmed()
    a.start_scenario(NEWS)
    b.start_scenario(NEWS)
    assert a.scenarios.active.direction == b.scenarios.active.direction


def test_scenarios_are_deterministic():
    def log(name):
        sim = warmed()
        sim.start_scenario(name)
        return [(t.sim_tick, t.price, t.quantity) for r in sim.run(250) for t in r.trades]
    for name in SCENARIO_NAMES:
        assert log(name) == log(name)


def test_book_stays_almost_always_two_sided_through_every_scenario():
    for name in SCENARIO_NAMES:
        for seed in (42, 5):
            sim = warmed(seed)
            sim.start_scenario(name)
            one_sided = 0
            total = sim.scenarios.duration(name) + 200
            for _ in range(total):
                sim.step()
                one_sided += sim.engine.snapshot(1).spread is None
            assert one_sided <= 0.01 * total, (name, seed, one_sided)


def test_saved_params_file_loads_and_roundtrips(tmp_path):
    cfg = SimConfig.load()
    assert cfg.seed == 42 and cfg.maker.max_inventory == 400
    path = tmp_path / "p.json"
    cfg.save(path)
    assert SimConfig.load(path) == cfg
    assert SimConfig.from_dict(cfg.to_dict()) == cfg
    assert SimConfig.load(path, seed=9).seed == 9


def test_load_falls_back_to_defaults_when_file_missing(tmp_path):
    assert SimConfig.load(tmp_path / "nope.json") == SimConfig()
