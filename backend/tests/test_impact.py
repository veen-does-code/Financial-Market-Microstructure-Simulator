"""Per-order metrics and five-tick price impact for user orders (owner: M2)."""
from app.analytics.metrics import IMPACT_WINDOW_TICKS
from app.simulation.clock import Simulation
from app.simulation.config import SimConfig
from app.simulation.engine_factory import make_engine
from app.simulation.engine_types import BUY, MARKET, SELL, NewOrder


def warmed():
    sim = Simulation(make_engine(), SimConfig.load())
    for _ in range(300):
        sim.step()
    return sim


def exact_mid(sim):
    s = sim.engine.snapshot(1)
    return (s.best_bid + s.best_ask) / 2


def test_user_order_gets_metrics_now_and_impact_after_five_ticks():
    sim = warmed()
    res = sim.submit_external(NewOrder("user", BUY, MARKET, 60, None, sim.tick))
    om = sim.get_order_metrics(res.order.id)
    assert om is not None and om.filled_qty > 0 and om.impact_ticks_5 is None
    updates = []
    for i in range(1, IMPACT_WINDOW_TICKS + 1):
        r = sim.step()
        updates += r.impact_updates
        if i < IMPACT_WINDOW_TICKS:
            assert not r.impact_updates
    assert len(updates) == 1 and updates[0].taker_order_id == res.order.id
    expected = exact_mid(sim) - om.reference_price           # BUY: mid after minus reference
    assert abs(updates[0].impact_ticks_5 - expected) < 1e-9
    assert sim.get_order_metrics(res.order.id).impact_ticks_5 == updates[0].impact_ticks_5
    for _ in range(10):                                      # reported exactly once
        assert not sim.step().impact_updates


def test_sell_impact_sign_is_flipped():
    sim = warmed()
    res = sim.submit_external(NewOrder("user", SELL, MARKET, 60, None, sim.tick))
    om = sim.get_order_metrics(res.order.id)
    for _ in range(IMPACT_WINDOW_TICKS):
        sim.step()
    done = sim.get_order_metrics(res.order.id)
    assert abs(done.impact_ticks_5 - (om.reference_price - exact_mid(sim))) < 1e-9


def test_only_user_orders_with_fills_are_tracked():
    sim = warmed()
    other = sim.submit_external(NewOrder("someone", BUY, MARKET, 5, None, sim.tick))
    assert sim.get_order_metrics(other.order.id) is None
    far = sim.submit_external(NewOrder("user", BUY, "LIMIT", 5, 1, sim.tick))   # rests, no fill
    assert sim.get_order_metrics(far.order.id) is None


def test_impact_waits_while_paused_and_arrives_when_ticks_resume():
    sim = warmed()
    res = sim.submit_external(NewOrder("user", BUY, MARKET, 20, None, sim.tick))
    assert sim.get_order_metrics(res.order.id).impact_ticks_5 is None   # no steps taken
    for _ in range(IMPACT_WINDOW_TICKS):
        sim.step()
    assert sim.get_order_metrics(res.order.id).impact_ticks_5 is not None


def test_reset_forgets_tracked_orders():
    sim = warmed()
    res = sim.submit_external(NewOrder("user", BUY, MARKET, 20, None, sim.tick))
    sim.reset()
    assert sim.get_order_metrics(res.order.id) is None
