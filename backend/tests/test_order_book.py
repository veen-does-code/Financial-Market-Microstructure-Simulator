"""Book depth, cancellation and input boundaries through the public interface."""

from dataclasses import replace

import pytest

from app.engine import Engine, Order, PriceLevel, Snapshot


def limit(order_id, side, price, quantity):
    return Order(id=order_id, side=side, type="limit", quantity=quantity,
                 timestamp=1, owner="maker", price=price)


def test_non_crossing_orders_rest_and_depth_counts_price_levels():
    engine = Engine()
    assert engine.snapshot(10) == Snapshot((), (), None)
    for order in (
        limit("b1", "buy", 99, 3), limit("b2", "buy", 100, 4),
        limit("b3", "buy", 99, 5), limit("s1", "sell", 102, 7),
        limit("s2", "sell", 101, 9),
    ):
        result = engine.submit(order)
        assert result.status == "ACCEPTED"
        assert result.trace.order == order
        assert result.trades == result.trace.fills == ()

    before = engine.snapshot(10)
    assert before == Snapshot(
        (PriceLevel(100, 4), PriceLevel(99, 8)),
        (PriceLevel(101, 9), PriceLevel(102, 7)),
        None,
    )
    assert engine.snapshot(1) == Snapshot(before.bids[:1], before.asks[:1], None)
    assert engine.snapshot(0) == Snapshot((), (), None)
    assert engine.cancel("s1")
    assert before.asks[1] == PriceLevel(102, 7)


def test_cancel_open_middle_order_preserves_fifo_and_skips_tombstones():
    engine = Engine()
    for order_id in ("one", "two", "three"):
        engine.submit(limit(order_id, "sell", 100, 2))

    assert engine.cancel("two")
    assert not engine.cancel("two")
    assert engine.snapshot(1).asks == (PriceLevel(100, 4),)
    result = engine.submit(limit("take", "buy", 100, 4))
    assert [trade.sell_order_id for trade in result.trades] == ["one", "three"]
    assert engine.snapshot(1) == Snapshot((), (), 100)
    for closed in ("one", "three", "take", "unknown"):
        assert not engine.cancel(closed)


def test_cancel_partially_filled_resting_order_then_replace_at_same_price():
    engine = Engine()
    engine.submit(limit("old", "buy", 101, 5))
    engine.submit(limit("worse", "buy", 99, 2))
    engine.submit(limit("sell", "sell", 101, 2))
    assert engine.snapshot(1).bids == (PriceLevel(101, 3),)
    assert engine.cancel("old")
    assert engine.snapshot(1).bids == (PriceLevel(99, 2),)

    engine.submit(limit("new", "buy", 101, 3))
    sweep = engine.submit(Order("sweep", "sell", "market", 6, 2, "user"))
    assert [trade.buy_order_id for trade in sweep.trades] == ["new", "worse"]
    assert sweep.filled_quantity == 5
    assert engine.snapshot(2) == Snapshot((), (), 99)


@pytest.mark.parametrize("depth", [-1, 1.5, True])
def test_invalid_depth(depth):
    with pytest.raises(ValueError):
        Engine().snapshot(depth)


@pytest.mark.parametrize("changes", [
    {"quantity": 0}, {"quantity": -1}, {"quantity": True}, {"quantity": 1.5},
    {"price": 99.5}, {"price": True}, {"price": None}, {"type": "market"},
    {"side": "short"}, {"type": "stop"}, {"owner": ""}, {"id": ""},
])
def test_invalid_orders(changes):
    with pytest.raises(ValueError):
        replace(limit("order", "sell", 100, 1), **changes)


def test_duplicate_id_rejection_leaves_book_intact():
    engine = Engine()
    maker = limit("existing", "sell", 100, 3)
    engine.submit(maker)
    before = engine.snapshot(10)
    with pytest.raises(ValueError, match="duplicate order id"):
        engine.submit(replace(maker, side="buy"))
    assert engine.snapshot(10) == before
    engine.cancel("existing")
    with pytest.raises(ValueError, match="duplicate order id"):
        engine.submit(maker)
