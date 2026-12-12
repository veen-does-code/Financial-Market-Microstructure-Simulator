"""Public interface smoke test for the issue #1 fixture engine."""

from app.engine import Engine, ExecutionTrace, Fill, Order, PriceLevel, Snapshot, Trade


def test_stub_contract():
    engine = Engine()
    order = Order(id="user-buy", side="buy", type="market", quantity=3, timestamp=8, owner="user")
    result = engine.submit(order)

    assert result.order == order
    assert result.trades == (Trade("stub-trade", 101, 2, "user-buy", "stub-ask", 8),)
    assert result.trace == ExecutionTrace(order, (Fill("stub-ask", 101, 2, 1),))
    assert result.status == "PARTIALLY_FILLED"
    assert engine.snapshot(1) == Snapshot((PriceLevel(99, 2),), (PriceLevel(101, 2),), 100)
    assert engine.snapshot(0) == Snapshot((), (), 100)
    assert engine.cancel("stub-ask")
    assert not engine.cancel("unknown")
