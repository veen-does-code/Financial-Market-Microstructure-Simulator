"""Metrics tests (owner: M2). Numbers are hand-calculated."""
from app.analytics.metrics import market_metrics, order_metrics, update_impact
from app.simulation.engine_types import BUY, SELL, LIMIT, MARKET, NewOrder
from app.simulation.engine_factory import make_engine


def build():
    e = make_engine()
    for p, q in [(10025, 40), (10050, 35), (10120, 25)]:
        e.submit(NewOrder("m", SELL, LIMIT, q, p, 1))
    for p, q in [(9975, 50), (9950, 50)]:
        e.submit(NewOrder("m", BUY, LIMIT, q, p, 1))
    return e


def test_buy_slippage_split():
    # mid = 10000, best ask = 10025. avg = (40*10025 + 35*10050 + 25*10120)/100 = 10057.5
    e = build()
    r = e.submit(NewOrder("u", BUY, MARKET, 100, None, 2))
    m = order_metrics(r.trace)
    assert m.reference_price == 10000
    assert m.avg_fill_price == 10057.5
    assert m.slippage_ticks == 57.5
    assert m.spread_cost_ticks == 25          # best ask - mid
    assert m.depth_cost_ticks == 32.5         # remainder from walking the book
    assert abs(m.slippage_bps - 57.5) < 1e-9
    assert m.levels_consumed == 3


def test_sell_slippage_sign():
    e = build()
    r = e.submit(NewOrder("u", SELL, MARKET, 60, None, 2))   # 50 @ 9975, 10 @ 9950
    m = order_metrics(r.trace)
    assert m.avg_fill_price == (50 * 9975 + 10 * 9950) / 60
    assert m.slippage_ticks > 0 and m.spread_cost_ticks == 25


def test_unfilled_order_has_no_slippage():
    r = make_engine().submit(NewOrder("u", BUY, MARKET, 5, None, 1))
    m = order_metrics(r.trace)
    assert m.slippage_ticks is None and m.avg_fill_price is None


def test_reference_falls_back_to_last_trade():
    e = make_engine()
    e.submit(NewOrder("a", SELL, LIMIT, 5, 10000, 1))
    e.submit(NewOrder("b", BUY, MARKET, 5, None, 1))        # last trade = 10000, book empty
    e.submit(NewOrder("a", SELL, LIMIT, 5, 10010, 2))
    r = e.submit(NewOrder("u", BUY, MARKET, 5, None, 2))    # one-sided: no mid_before
    m = order_metrics(r.trace, last_trade_price=10000)
    assert m.reference_price == 10000 and m.slippage_ticks == 10
    assert m.spread_cost_ticks is None                      # cannot split without a mid


def test_impact_sign():
    e = build()
    m = order_metrics(e.submit(NewOrder("u", BUY, MARKET, 40, None, 2)).trace)
    assert update_impact(m, 10010).impact_ticks_5 == 10      # price rose after a buy
    assert update_impact(m, 9990).impact_ticks_5 == -10


def test_market_metrics():
    e = build()
    mm = market_metrics(e.snapshot(10), [])
    assert (mm.best_bid, mm.best_ask, mm.mid, mm.spread) == (9975, 10025, 10000, 50)
    assert mm.depth_bid_top5 == 100 and mm.depth_ask_top5 == 100 and mm.imbalance == 0
    assert mm.vwap_window is None


def test_vwap_window_uses_recent_trades_only():
    e = make_engine()
    e.submit(NewOrder("a", SELL, LIMIT, 10, 10000, 1))
    t1 = e.submit(NewOrder("b", BUY, MARKET, 10, None, 1)).trades
    e.submit(NewOrder("a", SELL, LIMIT, 10, 10100, 100))
    t2 = e.submit(NewOrder("b", BUY, MARKET, 10, None, 100)).trades
    e.submit(NewOrder("a", SELL, LIMIT, 1, 10200, 100))
    mm = market_metrics(e.snapshot(5), t1 + t2)
    assert mm.vwap_window == 10100 and mm.volume_window == 10


def test_half_tick_mid_is_kept():
    e = make_engine()
    e.submit(NewOrder("m", BUY, LIMIT, 10, 9999, 1))
    e.submit(NewOrder("m", SELL, LIMIT, 10, 10002, 1))       # spread 3 ticks, mid 10000.5
    r = e.submit(NewOrder("u", BUY, MARKET, 5, None, 2))
    m = order_metrics(r.trace)
    assert m.reference_price == 10000.5
    assert m.slippage_ticks == 1.5 and m.spread_cost_ticks == 1.5 and m.depth_cost_ticks == 0
