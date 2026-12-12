"""Contract-v2 checks. Runs on whichever engine make_engine() returns (the same checks apply to M1's engine). Checks the engine honours the v2 contract invariants (the same checks M1's engine
should pass)."""
from app.simulation.engine_types import (BUY, SELL, LIMIT, MARKET, NewOrder, OPEN, FILLED,
                                         PARTIALLY_FILLED, CANCELLED, REJECTED)
from app.simulation.engine_factory import make_engine


def lim(side, q, p, owner="x", t=1):
    return NewOrder(owner, side, LIMIT, q, p, t)


def mkt(side, q, owner="x", t=1):
    return NewOrder(owner, side, MARKET, q, None, t)


def book():
    e = make_engine()
    for p, q in [(10025, 40), (10050, 35), (10120, 25)]:
        e.submit(lim(SELL, q, p))
    for p, q in [(9975, 50), (9950, 50)]:
        e.submit(lim(BUY, q, p))
    return e


def test_non_crossing_limit_rests():
    r = make_engine().submit(lim(BUY, 10, 10000))
    assert r.order.status == OPEN and r.trades == [] and r.trace.fills == []


def test_market_sweep_trace_reconciles():
    r = book().submit(mkt(BUY, 100))
    assert [(f.price, f.quantity) for f in r.trace.fills] == [(10025, 40), (10050, 35), (10120, 25)]
    assert r.order.status == FILLED
    assert sum(f.quantity for f in r.trace.fills) == r.trace.filled_qty == sum(t.quantity for t in r.trades)
    assert all(t.taker_side == BUY for t in r.trades)
    assert r.trace.levels_consumed == 3 and r.trace.mid_before == 10000


def test_trades_at_resting_price_and_time_priority():
    e = make_engine()
    a = e.submit(lim(SELL, 5, 10000, "a")).order
    b = e.submit(lim(SELL, 5, 10000, "b")).order
    r = e.submit(lim(BUY, 6, 10010))
    assert [t.maker_order_id for t in r.trades] == [a.id, b.id]
    assert all(t.price == 10000 for t in r.trades)


def test_market_remainder_cancelled_never_rests():
    e = make_engine()
    e.submit(lim(SELL, 5, 10000))
    r = e.submit(mkt(BUY, 8))
    assert r.order.status == PARTIALLY_FILLED and r.order.cancelled_qty == 3
    assert e.snapshot(5).bids == []


def test_market_with_no_liquidity():
    r = make_engine().submit(mkt(BUY, 5))
    assert r.order.status == CANCELLED and r.rejected == "NO_LIQUIDITY"


def test_limit_partial_fill_then_rests():
    e = make_engine()
    e.submit(lim(SELL, 5, 10000))
    r = e.submit(lim(BUY, 8, 10000))
    assert r.order.status == PARTIALLY_FILLED
    assert e.snapshot(5).bids[0].quantity == 3


def test_cancel_cases():
    e = make_engine()
    o = e.submit(lim(BUY, 5, 10000)).order
    assert e.cancel(o.id).cancelled_qty == 5
    assert e.cancel(o.id).rejected == "ALREADY_FINAL"
    assert e.cancel("nope").rejected == "UNKNOWN_ORDER"
    assert e.snapshot(5).bids == []


def test_rejects_bad_input_without_raising():
    e = make_engine()
    assert e.submit(lim(BUY, 0, 10000)).order.status == REJECTED
    assert e.submit(lim(BUY, 5, 0)).rejected == "INVALID_PRICE"


def test_empty_book_snapshot_is_legal():
    s = make_engine().snapshot(5)
    assert s.best_bid is None and s.mid is None and s.spread is None
