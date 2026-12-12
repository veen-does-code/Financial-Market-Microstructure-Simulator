"""Simulation, agents and market-stability tests (owner: M2)."""
from app.analytics.metrics import market_metrics
from app.simulation.agents import MarketMaker, MarketView, MomentumTrader, NoiseTrader
from app.simulation.clock import Simulation, SEED_OWNER
from app.simulation.config import SimConfig
from app.simulation.engine_types import BUY, SELL, MARKET, NewOrder
from app.simulation.engine_factory import make_engine


def trade_log(seed, ticks=400):
    sim = Simulation(make_engine(), SimConfig(seed=seed))
    return [(t.sim_tick, t.price, t.quantity, t.taker_side)
            for r in sim.run(ticks) for t in r.trades]


def test_same_seed_same_market():
    assert trade_log(7) == trade_log(7)


def test_different_seed_different_market():
    assert trade_log(7) != trade_log(8)


def test_book_never_empty_after_reset():
    sim = Simulation(make_engine(), SimConfig())
    s = sim.engine.snapshot(5)
    assert s.bids and s.asks and s.spread > 0
    assert all(sim.engine.get_order(o).owner == SEED_OWNER
               for o in ["O-000001", "O-000002"])


def test_reset_restores_identical_start():
    sim = Simulation(make_engine(), SimConfig(seed=3))
    first = [t.price for r in sim.run(200) for t in r.trades]
    sim.reset()
    assert [t.price for r in sim.run(200) for t in r.trades] == first


def test_agents_only_use_their_own_names():
    sim = Simulation(make_engine(), SimConfig())
    names = {a.name for a in sim.agents}
    for r in sim.run(100):
        for res in r.results:
            assert res.order.owner in names


def test_maker_shrinks_the_risky_side_but_keeps_the_book_two_sided():
    from app.simulation.config import MakerConfig
    cfg = MakerConfig(max_inventory=100)
    m = MarketMaker("maker-1", __import__("random").Random(1), cfg)
    m.inventory = 100
    acts = m.act(MarketView(1, make_engine().snapshot(5), [], 10000))
    bids = [a for a in acts if a.side == BUY]
    asks = [a for a in acts if a.side == SELL]
    assert bids and asks                                   # never one-sided
    assert all(b.quantity == cfg.size_per_level // 8 for b in bids)   # token size
    assert all(a.quantity == cfg.size_per_level for a in asks)        # full size
    assert min(a.price for a in asks) < min(b.price for b in bids) + 10000  # sanity


def test_momentum_triggers_on_a_rise():
    import random
    from app.simulation.config import MomentumConfig
    from app.simulation.engine_types import Snapshot
    cfg = MomentumConfig(window=5, threshold=10, cooldown=3)
    m = MomentumTrader("momentum-1", random.Random(1), cfg)
    out = []
    for i, p in enumerate([10000, 10003, 10006, 10009, 10012, 10015]):
        snap = Snapshot(i, [], [], None, None, None, p, None)
        out += m.act(MarketView(i, snap, [], 10000))
    assert out and out[0].side == BUY and out[0].type == MARKET


def test_user_order_enters_same_engine_and_moves_book():
    sim = Simulation(make_engine(), SimConfig())
    for _ in sim.run(50):
        pass
    before = sim.engine.snapshot(5).asks[0].price
    res = sim.submit_external(NewOrder("user", BUY, MARKET, 500, None, sim.tick))
    assert res.trace.filled_qty > 0 and res.order.owner == "user"
    assert sim.engine.snapshot(5).best_ask >= before


def test_market_stays_healthy_after_a_large_sweep():
    sim = Simulation(make_engine(), SimConfig(seed=5))
    list(sim.run(200))
    sim.submit_external(NewOrder("user", SELL, MARKET, 800, None, sim.tick))
    list(sim.run(300))
    s = sim.engine.snapshot(5)
    assert s.bids and s.asks and s.spread is not None and s.spread < 100


def test_stable_across_seeds():
    """Spread bounded, book two-sided, price does not run away, maker inventory limited."""
    for seed in range(8):
        sim = Simulation(make_engine(), SimConfig(seed=seed))
        spreads, mids = [], []
        for _ in sim.run(3000):
            m = market_metrics(sim.engine.snapshot(5), list(sim.recent_trades))
            assert m.spread is not None, f"one-sided book, seed {seed}, tick {sim.tick}"
            spreads.append(m.spread)
            mids.append(m.mid)
        assert max(spreads) <= 40, f"spread blew up, seed {seed}"
        assert 9800 < min(mids) and max(mids) < 10200, f"price ran away, seed {seed}"
        maker = [a for a in sim.agents if a.name.startswith("maker")][0]
        assert abs(maker.inventory) <= SimConfig().maker.max_inventory
