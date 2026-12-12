"""Price-time priority, market remainders and one trace entry per trade."""

import pytest

from app.engine import Engine, ExecutionTrace, Fill, Order, PriceLevel, Snapshot


@pytest.mark.parametrize(("side", "limit_price"), [("buy", 105), ("sell", 95)])
def test_crossing_limit_executes_at_resting_price(side, limit_price):
    engine = Engine()
    buying = side == "buy"
    engine.submit(Order("maker", "sell" if buying else "buy", "limit", 7, 1, "maker", 100))
    taker = Order("taker", side, "limit", 2, 6, "user", limit_price)
    result = engine.submit(taker)

    assert result.order == taker
    assert result.filled_quantity == 2
    assert result.status == "FILLED"
    trade, = result.trades
    assert (trade.price, trade.quantity, trade.timestamp) == (100, 2, 6)
    assert (trade.buy_order_id, trade.sell_order_id) == (
        ("taker", "maker") if buying else ("maker", "taker")
    )
    assert result.trace == ExecutionTrace(taker, (Fill("maker", 100, 2, 1),))
    snapshot = engine.snapshot(1)
    assert (snapshot.asks if buying else snapshot.bids) == (PriceLevel(100, 5),)
    assert snapshot.last_trade_price == 100


@pytest.mark.parametrize(("side", "best", "next_price"), [
    ("buy", 100, 102), ("sell", 102, 100),
])
def test_market_sweeps_by_price_then_fifo_and_reconciles_trace(side, best, next_price):
    engine = Engine()
    resting_side = "sell" if side == "buy" else "buy"
    for order_id, price, quantity in [
        ("worse", next_price, 6), ("first", best, 2), ("second", best, 4),
    ]:
        engine.submit(Order(order_id, resting_side, "limit", quantity, 1, "maker", price))
    taker = Order("sweep", side, "market", 9, 2, "user")
    result = engine.submit(taker)

    assert result.status == "FILLED"
    assert result.trace == ExecutionTrace(taker, (
        Fill("first", best, 2, 1), Fill("second", best, 4, 2), Fill("worse", next_price, 3, 3),
    ))
    for trade, fill in zip(result.trades, result.trace.fills, strict=True):
        assert (trade.price, trade.quantity) == (fill.price, fill.quantity)
        counterparties = (trade.buy_order_id, trade.sell_order_id)
        expected = (taker.id, fill.resting_order_id) if side == "buy" else (fill.resting_order_id, taker.id)
        assert counterparties == expected
    assert len({trade.id for trade in result.trades}) == 3
    assert sum(t.quantity for t in result.trades) == result.filled_quantity == taker.quantity
    assert engine.snapshot(1).last_trade_price == next_price

    # The partially consumed order retains priority on the next submission.
    engine.submit(Order("later", resting_side, "limit", 2, 3, "maker", next_price))
    following = engine.submit(Order("again", side, "market", 3, 4, "noise"))
    assert following.trace.fills == (Fill("worse", next_price, 3, 1),)
    assert following.trades[0].id not in {trade.id for trade in result.trades}


@pytest.mark.parametrize(("side", "outside"), [("buy", 101), ("sell", 99)])
def test_limit_remainder_rests_at_its_own_price_and_respects_limit(side, outside):
    engine = Engine()
    buying = side == "buy"
    opposite = "sell" if buying else "buy"
    engine.submit(Order("near", opposite, "limit", 2, 1, "maker", 100))
    engine.submit(Order("far", opposite, "limit", 5, 2, "maker", outside))
    result = engine.submit(Order("partial", side, "limit", 6, 3, "user", 100))
    assert result.status == "PARTIALLY_FILLED"
    assert result.filled_quantity == 2
    snapshot = engine.snapshot(5)
    assert (snapshot.bids if buying else snapshot.asks) == (PriceLevel(100, 4),)
    assert (snapshot.asks if buying else snapshot.bids) == (PriceLevel(outside, 5),)
    assert engine.cancel("partial")


@pytest.mark.parametrize("side", ["buy", "sell"])
def test_market_remainder_never_rests_and_empty_market_preserves_last_trade(side):
    engine = Engine()
    opposite = "sell" if side == "buy" else "buy"
    engine.submit(Order("maker", opposite, "limit", 2, 0, "maker", 99))
    partial = engine.submit(Order("partial", side, "market", 8, 1, "user"))
    assert partial.status == "PARTIALLY_FILLED"
    assert partial.trace.fills == (Fill("maker", 99, 2, 1),)
    empty = engine.submit(Order("empty", side, "market", 1, 2, "user"))
    assert empty.status == "UNFILLED"
    assert empty.trace == ExecutionTrace(empty.order, ())
    assert empty.trades == ()
    assert not engine.cancel("partial")
    assert not engine.cancel("empty")
    assert engine.snapshot(10) == Snapshot((), (), 99)
