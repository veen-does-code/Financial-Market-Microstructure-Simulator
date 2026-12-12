"""Public contract tests for book depth, order lifecycle, reset and validation."""

from dataclasses import FrozenInstanceError, replace
from decimal import Decimal

import pytest

from app.engine import TICK_SIZE, BookLevel, CancelResult, Engine, NewOrder, Snapshot, TraceFill, Trade


def quote(side, price, quantity, tick=1):
    return NewOrder("maker-1", side, "LIMIT", quantity, price, tick)


def test_non_crossing_limits_rest_with_depth_sorted_by_price():
    engine = Engine()
    assert TICK_SIZE == Decimal("0.01")
    assert engine.snapshot() == Snapshot(0, [], [], None, None, None, None, None)
    for price, quantity in [(99, 3), (100, 4), (99, 5)]:
        result = engine.submit(quote("BUY", price, quantity))
        assert result.order.status == "OPEN" and result.order.resting_qty == quantity
        assert result.rejected is None and result.trades == result.trace.fills == []
        assert result.trace.unfilled_qty == quantity and result.trace.avg_price is None
    engine.submit(quote("SELL", 102, 7))
    engine.submit(quote("SELL", 101, 9))
    snap = engine.snapshot()
    assert snap == Snapshot(
        1, [BookLevel(100, 4, 1), BookLevel(99, 8, 2)],
        [BookLevel(101, 9, 1), BookLevel(102, 7, 1)], 100, 101, 100, None, 1,
    )
    assert engine.snapshot(1) == replace(snap, bids=snap.bids[:1], asks=snap.asks[:1])
    assert engine.snapshot(0) == replace(snap, bids=[], asks=[])


def test_default_depth_is_ten_levels_per_side():
    engine = Engine()
    for offset in range(12):
        engine.submit(quote("BUY", 100 - offset, 1))
        engine.submit(quote("SELL", 101 + offset, 2))
    snap = engine.snapshot()
    assert [level.price for level in snap.bids] == list(range(100, 90, -1))
    assert [level.price for level in snap.asks] == list(range(101, 111))


def test_cancel_by_id_and_skip_cancelled_order_at_same_price():
    engine = Engine()
    orders = [engine.submit(quote("SELL", 100, 2)).order for _ in range(3)]
    assert [o.id for o in orders] == ["O-000001", "O-000002", "O-000003"]
    middle = orders[1]
    cancel = engine.cancel(middle.id)
    assert cancel == CancelResult(replace(middle, status="CANCELLED", cancelled_qty=2), 2, None)
    assert cancel.order == engine.get_order(middle.id)
    assert engine.cancel(middle.id) == CancelResult(cancel.order, 0, "ALREADY_FINAL")
    assert engine.cancel("unknown") == CancelResult(None, 0, "UNKNOWN_ORDER")
    assert engine.snapshot().asks == [BookLevel(100, 4, 2)]

    result = engine.submit(quote("BUY", 100, 4))
    assert [t.maker_order_id for t in result.trades] == [orders[0].id, orders[2].id]
    for order in (orders[0], orders[2], result.order):
        final = engine.get_order(order.id)
        assert final.status == "FILLED"
        assert engine.cancel(order.id) == CancelResult(final, 0, "ALREADY_FINAL")


def test_cancel_part_filled_remainder_then_reuse_price_level():
    engine = Engine()
    first = engine.submit(quote("BUY", 101, 5)).order
    lower = engine.submit(quote("BUY", 99, 2)).order
    engine.submit(quote("SELL", 101, 2))
    cancelled = engine.cancel(first.id)
    assert cancelled.cancelled_qty == 3
    assert cancelled.order.status == "CANCELLED"
    assert cancelled.order.filled_qty + cancelled.order.cancelled_qty == first.quantity
    assert engine.snapshot().bids == [BookLevel(99, 2, 1)]

    new = engine.submit(quote("BUY", 101, 3)).order
    result = engine.submit(NewOrder("user", "SELL", "MARKET", 6, None, 2))
    assert [t.maker_order_id for t in result.trades] == [new.id, lower.id]
    assert result.order.filled_qty == 5 and result.order.cancelled_qty == 1


def test_reset_clears_book_history_clock_and_trade_price_and_accepts_seeds():
    engine = Engine()
    old = engine.submit(quote("SELL", 100, 2, 4)).order
    traded = engine.submit(quote("BUY", 100, 2, 5)).trades[0]
    engine.reset()
    assert engine.snapshot() == Snapshot(0, [], [], None, None, None, None, None)
    assert engine.get_order(old.id) is None
    assert engine.cancel(old.id).rejected == "UNKNOWN_ORDER"

    engine.reset(seed_orders=[quote("BUY", 99, 1), quote("SELL", 101, 1)])
    snap = engine.snapshot()
    assert (snap.sim_tick, snap.best_bid, snap.best_ask, snap.mid, snap.spread) == (1, 99, 101, 100, 2)
    assert snap.last_trade_price is None
    result = engine.submit(quote("BUY", 102, 1, 3))
    assert result.order.id == "O-000005"
    trade = result.trades[0]
    assert trade.id == "T-000002" and trade.seq > result.order.seq > traded.seq
    assert (engine.snapshot().best_bid, engine.snapshot().best_ask) == (99, None)
    assert engine.snapshot().mid is None and engine.snapshot().spread is None


@pytest.mark.parametrize(("changes", "reason"), [
    ({"quantity": 0}, "INVALID_QUANTITY"), ({"quantity": -1}, "INVALID_QUANTITY"),
    ({"quantity": True}, "INVALID_QUANTITY"), ({"quantity": 1.5}, "INVALID_QUANTITY"),
    ({"quantity": "2"}, "INVALID_QUANTITY"), ({"price": 99.5}, "INVALID_PRICE"),
    ({"price": True}, "INVALID_PRICE"), ({"price": None}, "INVALID_PRICE"),
    ({"price": 0}, "INVALID_PRICE"), ({"price": -1}, "INVALID_PRICE"),
    ({"type": "MARKET"}, "INVALID_PRICE"),
])
def test_submit_returns_structured_rejection_without_matching(changes, reason):
    engine = Engine()
    maker = engine.submit(quote("SELL", 99, 4)).order
    result = engine.submit(replace(quote("BUY", 99, 1), **changes))
    assert result.rejected == reason and result.order.status == "REJECTED"
    assert result.order.resting_qty == 0
    assert result.order.filled_qty + result.order.cancelled_qty == result.order.quantity
    assert type(result.order.quantity) is int
    assert result.order.price is None or type(result.order.price) is int
    assert result.trades == [] and result.trace.fills == []
    assert result.trace.best_ask_before == 99 and result.trace.mid_before is None
    assert engine.get_order(result.order.id) == result.order
    assert engine.cancel(result.order.id).rejected == "ALREADY_FINAL"
    assert engine.get_order(maker.id) == maker


@pytest.mark.parametrize("changes", [
    {"side": "buy"}, {"type": "limit"}, {"owner": ""}, {"sim_tick": True}, {"sim_tick": -1},
])
def test_new_order_requires_contract_enums_owner_and_tick(changes):
    with pytest.raises(ValueError):
        replace(quote("BUY", 99, 1), **changes)


@pytest.mark.parametrize("depth", [-1, 1.5, True])
def test_invalid_depth(depth):
    with pytest.raises(ValueError):
        Engine().snapshot(depth)


@pytest.mark.parametrize(("price", "quantity"), [(100.5, 1), (100, 1.5), (True, 1), (100, 0)])
def test_trade_and_trace_fill_require_integer_prices_and_quantities(price, quantity):
    with pytest.raises(ValueError):
        Trade("T-000001", 3, 1, price, quantity, "O-000002", "O-000001", "BUY")
    with pytest.raises(ValueError):
        TraceFill(1, "O-000001", price, quantity, 2, 1)


def test_public_results_cannot_mutate_engine_state():
    engine = Engine()
    maker = engine.submit(quote("BUY", 100, 3)).order
    with pytest.raises(FrozenInstanceError):
        engine.get_order(maker.id).quantity = 400
    engine.snapshot().bids.clear()
    assert engine.snapshot().bids == [BookLevel(100, 3, 1)]


@pytest.mark.parametrize("quantity", [0, -1])
@pytest.mark.parametrize("has_liquidity", [False, True])
def test_invalid_market_quantity_is_rejected_before_matching(quantity, has_liquidity):
    engine = Engine()
    if has_liquidity:
        engine.submit(quote("SELL", 100, 5, tick=0))
    before = engine.snapshot()

    result = engine.submit(NewOrder("user", "BUY", "MARKET", quantity, None, 0))
    assert result.rejected == "INVALID_QUANTITY"
    assert result.order.status == "REJECTED" and result.order.filled_qty == 0
    assert result.trades == result.trace.fills == []
    assert engine.snapshot() == before


def test_mass_cancellation_preserves_live_depth_and_fifo_when_a_level_reopens():
    engine = Engine()
    # Ten levels of 50 orders each. Leave gaps at the head, middle and tail.
    orders = [engine.submit(quote("SELL", 100 + i // 50, 2)).order for i in range(500)]
    survivors = {49, 102, 144, 497}
    for index, order in enumerate(orders):
        if index not in survivors:
            assert engine.cancel(order.id).cancelled_qty == 2

    # Price 104 still has cancelled entries waiting for lazy cleanup.
    replacement = engine.submit(quote("SELL", 104, 3)).order
    assert engine.cancel(orders[200].id).rejected == "ALREADY_FINAL"
    assert engine.snapshot().asks == [
        BookLevel(100, 2, 1), BookLevel(102, 4, 2), BookLevel(104, 3, 1), BookLevel(109, 2, 1),
    ]
    assert engine.snapshot(2).asks == [BookLevel(100, 2, 1), BookLevel(102, 4, 2)]
    sweep = engine.submit(NewOrder("user", "BUY", "MARKET", 11, None, 2))
    assert [t.maker_order_id for t in sweep.trades] == [
        orders[49].id, orders[102].id, orders[144].id, replacement.id, orders[497].id,
    ]
    assert sweep.order.status == "FILLED"
    assert engine.snapshot().asks == []


def test_reset_reseeds_over_live_and_cancelled_orders_without_reusing_ids():
    engine = Engine()
    old = engine.submit(quote("BUY", 100, 7)).order
    cancelled = engine.submit(quote("BUY", 100, 3)).order
    engine.cancel(cancelled.id)
    engine.reset([quote("BUY", 100, 4, tick=0)])

    for order in (old, cancelled):
        assert engine.get_order(order.id) is None
        assert engine.cancel(order.id) == CancelResult(None, 0, "UNKNOWN_ORDER")
    assert engine.snapshot().bids == [BookLevel(100, 4, 1)]
    sweep = engine.submit(NewOrder("user", "SELL", "MARKET", 5, None, 1))
    assert (sweep.order.filled_qty, sweep.order.cancelled_qty) == (4, 1)
    assert engine.snapshot().bids == []
