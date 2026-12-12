"""Replay the demo with exact simulation ticks and the normal REST transport."""

from fastapi.testclient import TestClient

from app.main import create_app


def test_seed_42_flash_crash_comparison(monkeypatch):
    monkeypatch.setenv("SIMULATION_SEED", "42")
    monkeypatch.delenv("FEATHERLESS_API_KEY", raising=False)
    app = create_app("simulation")
    # Without a lifespan context only our explicit calls advance the clock.
    client = TestClient(app)
    runtime = app.state.runtime
    orders = "/api/v1/orders"
    simulation = "/api/v1/simulation/"
    assert client.get("/health").json()["status"] == "ok"

    def advance_five():
        for _ in range(5):
            runtime.tick()

    def buy():
        response = client.post(orders, json={"side": "BUY", "type": "MARKET", "quantity": 100})
        assert response.status_code == 201
        order = response.json()
        assert order["fill_explanation"]["impact_status"] == "pending"
        return order

    def settled(order):
        advance_five()
        updated = client.get(orders + "/" + order["order_id"]).json()
        assert updated["run_id"] == order["run_id"]
        assert updated["fill_explanation"]["impact_status"] == "available"
        assert updated["fill_explanation"]["narrated"] is None
        return updated["fill_explanation"]["numbers"]

    for _ in range(2):
        client.post(simulation + "reset").raise_for_status()
        client.post(simulation + "speed", json={"multiplier": 0.5}).raise_for_status()
        normal = buy()
        assert "60 at ₹100.07, then 40 at ₹100.10" in normal["explanation"]
        client.post(simulation + "start").raise_for_status()
        baseline = settled(normal)
        assert baseline["avg_fill_price"] == "₹100.082"
        assert baseline["slippage_ticks"] == "₹0.082"
        assert baseline["depth_cost_ticks"] == "₹0.012"
        assert baseline["impact_ticks_5"] == "₹0.02"
        client.post("/api/v1/scenarios/FLASH_CRASH").raise_for_status()
        advance_five()
        assert runtime.simulation_loop.tick == 10
        shock = settled(buy())
        assert shock["slippage_ticks"] == "₹0.3235"
        assert shock["depth_cost_ticks"] == "₹0.2785"
        assert shock["impact_ticks_5"] == "₹-1.14"
        assert runtime.simulation_loop.tick == 15
        client.post(simulation + "pause").raise_for_status()
