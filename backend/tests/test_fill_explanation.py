"""Real order transport, including the five-simulation-tick update."""

import asyncio

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.models.schemas import OrderRequest

ORDERS = "/api/v1/orders"


def receive_fill(socket, order):
    for _ in range(40):
        event = socket.receive_json()
        if event["event"] == "fill_explanation":
            assert event["run_id"] == order["run_id"]
            assert event["payload"]["order_id"] == order["order_id"]
            return event["payload"]
    pytest.fail("No fill_explanation event")


@pytest.mark.parametrize("side", ["BUY", "SELL"])
def test_live_explanation_and_settlement(side, monkeypatch):
    async def paused_loop(runtime):
        await asyncio.Event().wait()

    monkeypatch.setattr("app.main._market_loop", paused_loop)
    app = create_app("simulation")
    runtime = app.state.runtime
    # Step manually without the wall-clock lifespan task. One runtime tick = one step here.
    runtime.set_speed(0.5)
    runtime.simulation_loop.agents = []
    with TestClient(app) as client, client.websocket_connect("/ws/market") as socket:
        snapshot = socket.receive_json()
        order = client.post(ORDERS, json=dict(side=side, type="MARKET", quantity=100)).json()
        assert order["run_id"] == snapshot["run_id"]
        assert order["explanation"]
        assert order["fill_explanation"]
        detail = receive_fill(socket, order)
        assert order["fill_explanation"] == detail
        assert order["explanation"] == detail["text"]
        first, second = order["fills"]
        assert f"60 at ₹{first['price']}, then 40 at ₹{second['price']}" in detail["text"]
        assert detail["impact_status"] == "pending"
        assert detail["order_metrics"]["impact_ticks_5"] is None
        path = ORDERS + "/" + order["order_id"]
        client.portal.call(runtime.start)
        for _ in range(4):
            client.portal.call(runtime.tick)
        assert client.get(path).json() == order
        client.portal.call(runtime.tick)
        latest = client.get(path).json()
        updated = receive_fill(socket, order)
        assert latest["fill_explanation"] == updated
        assert latest["explanation"] == updated["text"] != detail["text"]
        assert updated["impact_status"] == "available"
        assert updated["order_metrics"]["impact_ticks_5"] == 1.5
        assert updated["numbers"]["impact_ticks_5"] == "₹0.015"


def test_partial_then_zero_fill_and_reset():
    with TestClient(create_app("simulation")) as client:
        body = dict(type="MARKET", side="BUY", quantity=601)
        partial = client.post(ORDERS, json=body).json()
        assert "Unfilled quantity: 1." in partial["explanation"]
        empty = client.post(ORDERS, json=body).json()
        assert "Average fill price: unavailable." in empty["explanation"]
        assert empty["fill_explanation"]["impact_status"] == "unavailable"
        run = client.post("/api/v1/simulation/reset").json()["run_id"]
        assert run != partial["run_id"]
        assert client.get(ORDERS + "/" + partial["order_id"]).status_code == 404


def test_multiple_pending_orders_and_resting_maker():
    runtime = create_app("simulation").state.runtime
    runtime.simulation_loop.agents = []
    resting = runtime.submit(OrderRequest(side="SELL", type="LIMIT", quantity=1,
                                          limit_price="100.06"))
    orders = [runtime.submit(OrderRequest(side="BUY", type="MARKET", quantity=2))
              for _ in range(2)]
    maker = runtime.get_order(resting.order_id)
    assert maker.filled_quantity == 1
    assert maker.fill_explanation == resting.fill_explanation
    assert maker.fill_explanation.order_metrics["filled_qty"] == 0
    runtime.start()
    for _ in range(3):
        runtime.tick()
    for order in orders:
        detail = runtime.get_order(order.order_id).fill_explanation
        assert detail.order_id == order.order_id
        assert detail.impact_status == "available"
    assert runtime.get_order(orders[1].order_id).fill_explanation.numbers["impact_ticks_5"] == "₹0.00"
