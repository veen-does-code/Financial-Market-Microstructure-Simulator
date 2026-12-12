"""V2 matching, accounting and execution traces through the public interface."""

from dataclasses import fields

import pytest

from app.engine import (
    BookLevel, CancelResult, Engine, ExecutionTrace, NewOrder, Order, OrderStatus,
    OrderType, RejectReason, Side, Snapshot, SubmitResult, TraceFill, Trade,
)


def limit(engine, side, price, quantity, tick=1):
    return engine.submit(NewOrder("maker-1", side, "LIMIT", quantity, price, tick)).order


def market(engine, side, quantity, tick=5):
    return engine.submit(order_in=NewOrder("user", side, "MARKET", quantity, None, tick))


def assert_accounting(engine, result):
    order, trace = result.order, result.trace
    assert trace.taker_order_id == order.id and trace.side == order.side
    assert trace.requested_qty == order.quantity
    assert trace.unfilled_qty == order.quantity - order.filled_qty
    assert order.filled_qty + order.cancelled_qty + order.resting_qty == order.quantity
    assert sum(f.quantity for f in trace.fills) == trace.filled_qty == order.filled_qty
    assert sum(t.quantity for t in result.trades) == trace.filled_qty
    for step, (trade, fill) in enumerate(zip(result.trades, trace.fills, strict=True), 1):
        maker = engine.get_order(trade.maker_order_id)
        assert maker.filled_qty + maker.cancelled_qty + maker.resting_qty == maker.quantity
        assert trade.taker_order_id == order.id and trade.taker_side == order.side
        assert trade.sim_tick == order.sim_tick
        assert trade.price == maker.price == fill.price
        assert trade.quantity == fill.quantity
        assert fill.maker_order_id == maker.id and fill.step == step
        assert fill.level_depth_before - fill.level_depth_after == fill.quantity


@pytest.mark.parametrize(("side", "limit_price"), [("BUY", 105), ("SELL", 95)])
def test_crossing_limit_executes_at_maker_price(side, limit_price):
    engine = Engine()
    opposite = "SELL" if side == "BUY" else "BUY"
    maker = limit(engine, opposite, 100, 7)
    result = engine.submit(NewOrder("user", side, "LIMIT", 2, limit_price, 6))
    assert result.order.status == "FILLED" and result.rejected is None
    assert result.trace.fills == [TraceFill(1, maker.id, 100, 2, 7, 5)]
    assert result.trace.avg_price == 100 and result.trace.levels_consumed == 1
    assert engine.get_order(maker.id).status == "PARTIALLY_FILLED"
    assert engine.get_order(maker.id).resting_qty == 5
    assert maker.status == "OPEN"  # Previously returned orders are point-in-time values.
    assert_accounting(engine, result)


@pytest.mark.parametrize(("side", "best", "worse"), [("BUY", 100, 102), ("SELL", 102, 100)])
def test_market_sweep_price_priority_fifo_and_level_depth(side, best, worse):
    engine = Engine()
    opposite = "SELL" if side == "BUY" else "BUY"
    far = limit(engine, opposite, worse, 6)
    first = limit(engine, opposite, best, 2)
    second = limit(engine, opposite, best, 4)
    limit(engine, side, 98 if side == "BUY" else 104, 1)
    before = engine.snapshot()
    result = market(engine, side, 9)
    assert result.order.status == "FILLED" and result.order.resting_qty == 0
    assert first.seq < second.seq < result.order.seq
    assert result.trace.fills == [
        TraceFill(1, first.id, best, 2, 6, 4),
        TraceFill(2, second.id, best, 4, 4, 0),
        TraceFill(3, far.id, worse, 3, 6, 3),
    ]
    trace = result.trace
    assert (trace.best_bid_before, trace.best_ask_before, trace.mid_before) == (
        before.best_bid, before.best_ask, before.mid,
    )
    assert trace.avg_price == pytest.approx((best * 6 + worse * 3) / 9)
    assert trace.levels_consumed == 2
    assert [t.id for t in result.trades] == ["T-000001", "T-000002", "T-000003"]
    assert [t.seq for t in result.trades] == list(range(result.order.seq + 1, result.order.seq + 4))
    assert engine.get_order(first.id).status == engine.get_order(second.id).status == "FILLED"
    assert engine.snapshot().last_trade_price == worse
    assert_accounting(engine, result)

    later = limit(engine, opposite, worse, 2, tick=6)
    following = market(engine, side, 3, tick=7)
    assert result.trades[-1].seq < later.seq < following.order.seq < following.trades[0].seq
    assert following.trace.fills == [TraceFill(1, far.id, worse, 3, 5, 2)]


@pytest.mark.parametrize(("side", "outside"), [("BUY", 101), ("SELL", 99)])
def test_limit_remainder_rests_and_respects_its_limit(side, outside):
    engine = Engine()
    opposite = "SELL" if side == "BUY" else "BUY"
    limit(engine, opposite, 100, 2)
    limit(engine, opposite, outside, 5)
    result = engine.submit(NewOrder("user", side, "LIMIT", 6, 100, 3))
    assert result.order.status == "PARTIALLY_FILLED"
    assert (result.order.filled_qty, result.order.resting_qty, result.order.cancelled_qty) == (2, 4, 0)
    snap = engine.snapshot()
    assert (snap.bids if side == "BUY" else snap.asks) == [BookLevel(100, 4, 1)]
    assert (snap.asks if side == "BUY" else snap.bids) == [BookLevel(outside, 5, 1)]
    assert_accounting(engine, result)


@pytest.mark.parametrize("side", ["BUY", "SELL"])
def test_market_remainders_are_cancelled_and_never_rest(side):
    engine = Engine()
    opposite = "SELL" if side == "BUY" else "BUY"
    limit(engine, opposite, 99, 2)
    partial = market(engine, side, 8)
    assert partial.order.status == "PARTIALLY_FILLED" and partial.rejected is None
    assert (partial.order.filled_qty, partial.order.cancelled_qty, partial.order.resting_qty) == (2, 6, 0)
    assert engine.cancel(partial.order.id).rejected == "ALREADY_FINAL"
    assert_accounting(engine, partial)

    empty = market(engine, side, 1)
    assert empty.order.status == "CANCELLED" and empty.rejected == "NO_LIQUIDITY"
    assert empty.order.cancelled_qty == 1 and empty.order.resting_qty == 0
    assert empty.trades == [] and empty.trace.fills == []
    assert empty.trace.avg_price is None and empty.trace.levels_consumed == 0
    assert empty.trace.mid_before is None
    assert engine.snapshot() == Snapshot(5, [], [], None, None, None, 99, None)
    assert_accounting(engine, empty)


def test_public_field_names_and_enum_values():
    expected = {
        NewOrder: "owner side type quantity price sim_tick",
        Order: "id seq sim_tick owner side type quantity price filled_qty status cancelled_qty",
        Trade: "id seq sim_tick price quantity taker_order_id maker_order_id taker_side",
        TraceFill: "step maker_order_id price quantity level_depth_before level_depth_after",
        ExecutionTrace: (
            "taker_order_id side requested_qty filled_qty unfilled_qty best_bid_before "
            "best_ask_before mid_before fills avg_price levels_consumed"
        ),
        SubmitResult: "order trades trace rejected",
        BookLevel: "price quantity order_count",
        Snapshot: "sim_tick bids asks best_bid best_ask mid last_trade_price spread",
        CancelResult: "order cancelled_qty rejected",
    }
    for model, names in expected.items():
        assert [f.name for f in fields(model)] == names.split()
    assert set(Side) == {"BUY", "SELL"}
    assert set(OrderType) == {"LIMIT", "MARKET"}
    assert set(OrderStatus) == {"OPEN", "PARTIALLY_FILLED", "FILLED", "CANCELLED", "REJECTED"}
    assert set(RejectReason) == {
        "INVALID_QUANTITY", "INVALID_PRICE", "NO_LIQUIDITY", "UNKNOWN_ORDER", "ALREADY_FINAL",
    }


@pytest.mark.parametrize("side", ["BUY", "SELL"])
def test_market_on_empty_book_cannot_fill_when_liquidity_arrives_later(side):
    engine = Engine()
    empty = market(engine, side, 3, tick=0)
    assert empty.rejected == "NO_LIQUIDITY"
    assert empty.order.status == "CANCELLED" and empty.order.cancelled_qty == 3
    assert empty.trades == empty.trace.fills == []
    assert empty.trace.best_bid_before is None and empty.trace.best_ask_before is None
    assert empty.trace.mid_before is None and empty.trace.avg_price is None
    assert empty.trace.levels_consumed == 0
    assert_accounting(engine, empty)

    opposite = "SELL" if side == "BUY" else "BUY"
    maker = limit(engine, opposite, 100, 3)
    assert maker.status == "OPEN" and maker.resting_qty == 3
    assert engine.get_order(empty.order.id) == empty.order
    assert engine.snapshot().last_trade_price is None


@pytest.mark.parametrize(("order_type", "price"), [("LIMIT", 101), ("MARKET", None)])
def test_self_cross_preserves_fifo_across_owners(order_type, price):
    engine = Engine()
    first = limit(engine, "SELL", 100, 2)
    own = engine.submit(NewOrder("user", "SELL", "LIMIT", 3, 100, 1)).order
    last = limit(engine, "SELL", 100, 4)

    result = engine.submit(NewOrder("user", "BUY", order_type, 4, price, 1))
    assert result.order.id != own.id and result.order.status == "FILLED"
    assert result.trace.fills == [
        TraceFill(1, first.id, 100, 2, 9, 7),
        TraceFill(2, own.id, 100, 2, 7, 5),
    ]
    assert engine.get_order(own.id).resting_qty == 1
    assert engine.get_order(last.id) == last
    assert engine.snapshot().asks == [BookLevel(100, 5, 2)]
    assert_accounting(engine, result)


@pytest.mark.parametrize(("side", "opposite", "better", "outside"), [
    ("BUY", "SELL", 99, 101),
    ("SELL", "BUY", 101, 99),
])
def test_limit_sweeps_to_boundary_then_remainder_trades_as_maker(side, opposite, better, outside):
    engine = Engine()
    limit(engine, opposite, better, 2)
    limit(engine, opposite, 100, 3)
    untouched = limit(engine, opposite, outside, 4)

    incoming = engine.submit(NewOrder("user", side, "LIMIT", 9, 100, 2))
    assert [(t.price, t.quantity) for t in incoming.trades] == [(better, 2), (100, 3)]
    assert incoming.order.resting_qty == 4
    assert_accounting(engine, incoming)

    # A later trade updates the order's cumulative fill, but its arrival trace stays fixed.
    take = engine.submit(NewOrder("noise-1", opposite, "MARKET", 3, None, 3))
    assert take.trace.fills == [TraceFill(1, incoming.order.id, 100, 3, 4, 1)]
    assert_accounting(engine, take)
    assert engine.get_order(incoming.order.id).resting_qty == 1

    cancelled = engine.cancel(incoming.order.id)
    assert cancelled.cancelled_qty == 1
    assert cancelled.order.status == "CANCELLED" and cancelled.order.filled_qty == 8
    assert engine.get_order(untouched.id) == untouched
    assert incoming.trace.filled_qty == 5 and incoming.trace.unfilled_qty == 4


@pytest.mark.parametrize(("side", "opposite", "direction"), [("BUY", "SELL", 1), ("SELL", "BUY", -1)])
def test_oversized_sweep_executes_beyond_visible_depth(side, opposite, direction):
    engine = Engine()
    prices = [10_000 + direction * i for i in range(64)]
    for price in reversed(prices):
        limit(engine, opposite, price, 30)
        limit(engine, opposite, price, 70)
    before = engine.snapshot()
    assert len(before.asks if side == "BUY" else before.bids) == 10

    result = market(engine, side, 10_000)
    assert result.order.status == "PARTIALLY_FILLED"
    assert (result.order.filled_qty, result.order.cancelled_qty) == (6_400, 3_600)
    assert [(t.price, t.quantity) for t in result.trades] == [
        (price, size) for price in prices for size in (30, 70)
    ]
    assert len({t.id for t in result.trades}) == len(result.trades)
    assert len({t.maker_order_id for t in result.trades}) == len(result.trades)
    assert result.trace.levels_consumed == 64
    assert result.trace.avg_price == sum(prices) / len(prices)
    assert engine.snapshot() == Snapshot(5, [], [], None, None, None, prices[-1], None)
    assert_accounting(engine, result)
