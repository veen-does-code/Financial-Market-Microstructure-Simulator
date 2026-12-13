"""M3 contract checks that run with pytest or the standard unittest runner."""

import unittest

from fastapi.testclient import TestClient

from app.api.simulation_runtime import SimulationRuntime
from app.main import create_app
from app.models.schemas import OrderRequest
from app.realtime.broadcaster import Broadcaster


class BackendContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client_context = TestClient(create_app(mode="stub"))
        self.client = self.client_context.__enter__()

    def tearDown(self) -> None:
        self.client_context.__exit__(None, None, None)

    def test_initial_snapshot_and_order_updates(self) -> None:
        with self.client.websocket_connect("/ws/market") as socket:
            snapshot = socket.receive_json()
            self.assertEqual(snapshot["event"], "book_snapshot")
            self.assertEqual(snapshot["payload"]["mode"], "stub")
            self.assertEqual(snapshot["payload"]["asks"][0]["price"], "100.05")

            response = self.client.post(
                "/api/v1/orders",
                json={"side": "BUY", "type": "LIMIT", "quantity": 10, "limit_price": "99.50"},
            )
            self.assertEqual(response.status_code, 201)
            order = response.json()
            self.assertEqual(order["status"], "ACCEPTED")
            self.assertEqual(order["limit_price"], "99.50")
            update = socket.receive_json()
            self.assertEqual(update["event"], "order_update")
            self.assertEqual(update["run_id"], snapshot["run_id"])
            self.assertEqual(update["payload"]["order_id"], order["order_id"])

            self.assertEqual(
                self.client.get(f"/api/v1/orders/{order['order_id']}").json(), order
            )
            cancelled = self.client.delete(f"/api/v1/orders/{order['order_id']}")
            self.assertEqual(cancelled.status_code, 200)
            self.assertEqual(cancelled.json()["status"], "CANCELLED")
            self.assertEqual(socket.receive_json()["payload"]["status"], "CANCELLED")
            self.assertEqual(
                self.client.delete(f"/api/v1/orders/{order['order_id']}").status_code, 409
            )

    def test_validation_and_market_order_stub_policy(self) -> None:
        invalid = [
            {"side": "BUY", "type": "LIMIT", "quantity": 1},
            {"side": "BUY", "type": "MARKET", "quantity": 1, "limit_price": "1.00"},
            {"side": "BUY", "type": "MARKET", "quantity": 0},
            {"side": "BUY", "type": "MARKET", "quantity": 1.5},
            {"side": "BUY", "type": "LIMIT", "quantity": 1, "limit_price": "Infinity"},
        ]
        for body in invalid:
            with self.subTest(body=body):
                self.assertEqual(self.client.post("/api/v1/orders", json=body).status_code, 422)

        response = self.client.post(
            "/api/v1/orders", json={"side": "SELL", "type": "MARKET", "quantity": 3}
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["status"], "UNFILLED")
        self.assertEqual(response.json()["filled_quantity"], 0)

    def test_controls_fixture_events_and_reset(self) -> None:
        with self.client.websocket_connect("/ws/market") as socket:
            initial = socket.receive_json()
            started = self.client.post("/api/v1/simulation/start")
            self.assertEqual(started.json()["status"], "RUNNING")
            events = [socket.receive_json() for _ in range(5)]
            self.assertEqual(
                [event["event"] for event in events],
                ["trade", "order_update", "metrics_update", "scenario_update", "fill_explanation"],
            )
            self.assertTrue(all(event["run_id"] == initial["run_id"] for event in events))
            self.assertEqual(events[3]["payload"]["run_id"], initial["run_id"])

            self.assertEqual(
                self.client.post("/api/v1/simulation/speed", json={"multiplier": 2}).json()["speed"],
                2,
            )
            self.assertEqual(
                self.client.post("/api/v1/simulation/pause").json()["status"], "PAUSED"
            )
            reset = self.client.post("/api/v1/simulation/reset").json()
            self.assertNotEqual(reset["run_id"], initial["run_id"])
            self.assertEqual(reset["status"], "PAUSED")

    def test_scenario_and_cors(self) -> None:
        response = self.client.post("/api/v1/scenarios/FLASH_CRASH")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "STUB_ACKNOWLEDGED")
        self.assertEqual(self.client.post("/api/v1/scenarios/UNKNOWN").status_code, 422)
        preflight = self.client.options(
            "/api/v1/orders",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "POST",
            },
        )
        self.assertEqual(preflight.status_code, 200)
        self.assertEqual(preflight.headers["access-control-allow-origin"], "http://localhost:5173")


class EngineIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client_context = TestClient(create_app(mode="engine"))
        self.client = self.client_context.__enter__()

    def tearDown(self) -> None:
        self.client_context.__exit__(None, None, None)

    def test_market_buy_sweeps_real_book_and_broadcasts_real_trades(self) -> None:
        with self.client.websocket_connect("/ws/market") as socket:
            initial = socket.receive_json()
            self.assertEqual(initial["payload"]["mode"], "engine")
            self.assertEqual(initial["payload"]["spread"], "0.10")
            response = self.client.post(
                "/api/v1/orders", json={"side": "BUY", "type": "MARKET", "quantity": 110}
            )
            self.assertEqual(response.status_code, 201)
            order = response.json()
            self.assertEqual(order["status"], "FILLED")
            self.assertEqual(
                [(fill["price"], fill["quantity"]) for fill in order["fills"]],
                [("100.05", 100), ("100.10", 10)],
            )
            first, second, update = [socket.receive_json() for _ in range(3)]
            self.assertEqual([first["event"], second["event"], update["event"]],
                             ["trade", "trade", "order_update"])
            self.assertEqual(update["payload"]["order_id"], order["order_id"])
            market = self.client.get("/api/v1/market").json()
            self.assertEqual(market["asks"], [{"price": "100.10", "quantity": 65}])
            self.assertEqual(market["last_trade_price"], "100.10")

    def test_user_maker_fill_cancel_and_exchange_limits(self) -> None:
        bad_tick = self.client.post(
            "/api/v1/orders",
            json={"side": "BUY", "type": "LIMIT", "quantity": 1, "limit_price": "99.955"},
        )
        self.assertEqual(bad_tick.status_code, 422)
        resting = self.client.post(
            "/api/v1/orders",
            json={"side": "BUY", "type": "LIMIT", "quantity": 5, "limit_price": "99.96"},
        ).json()
        self.assertEqual(resting["status"], "ACCEPTED")
        sell = self.client.post(
            "/api/v1/orders", json={"side": "SELL", "type": "MARKET", "quantity": 3}
        ).json()
        self.assertEqual(sell["fills"][0]["price"], "99.96")
        maker = self.client.get(f"/api/v1/orders/{resting['order_id']}").json()
        self.assertEqual(maker["status"], "PARTIALLY_FILLED")
        self.assertEqual(maker["filled_quantity"], 3)
        self.assertEqual(maker["fills"][0]["price"], "99.96")
        self.assertEqual(
            self.client.delete(f"/api/v1/orders/{resting['order_id']}").json()["status"],
            "CANCELLED",
        )
        self.assertEqual(self.client.delete("/api/v1/orders/missing").status_code, 404)
        self.assertEqual(self.client.delete(f"/api/v1/orders/{resting['order_id']}").status_code, 409)

    def test_scenarios_wait_for_m2_and_reset_restores_seed_book(self) -> None:
        response = self.client.post("/api/v1/scenarios/FLASH_CRASH")
        self.assertEqual(response.status_code, 503)
        self.assertIn("M2", response.json()["detail"])
        original_run = self.client.get("/api/v1/market").json()["run_id"]
        self.client.post(
            "/api/v1/orders", json={"side": "BUY", "type": "MARKET", "quantity": 10}
        )
        reset = self.client.post("/api/v1/simulation/reset").json()
        self.assertNotEqual(reset["run_id"], original_run)
        self.assertEqual(reset["status"], "PAUSED")
        self.assertEqual(self.client.get("/api/v1/market").json()["asks"][0],
                         {"price": "100.05", "quantity": 100})


class _RecordingBroadcaster(Broadcaster):
    def __init__(self) -> None:
        super().__init__()
        self.events: list[tuple[str, dict]] = []

    def publish(self, event: str, run_id: str, payload: dict) -> None:
        self.events.append((event, payload))


class SimulationIntegrationTests(unittest.TestCase):
    def test_scenario_route_returns_started_and_broadcasts_event(self) -> None:
        with TestClient(create_app(mode="simulation")) as client:
            with client.websocket_connect("/ws/market") as socket:
                snapshot = socket.receive_json()
                response = client.post("/api/v1/scenarios/NEWS_SHOCK")
                metrics = socket.receive_json()
                self.assertEqual(metrics["event"], "metrics_update")
                self.assertEqual(metrics["run_id"], snapshot["run_id"])
                self.assertEqual(metrics["payload"]["spread"], snapshot["payload"]["spread"])
                self.assertEqual(metrics["payload"]["mid"], "100.00")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), {
                    "run_id": snapshot["run_id"], "scenario": "NEWS_SHOCK", "status": "STARTED",
                })
                update = socket.receive_json()
                self.assertEqual(update["event"], "scenario_update")
                self.assertEqual(update["run_id"], snapshot["run_id"])
                self.assertEqual(update["payload"]["scenario"], "NEWS_SHOCK")
                self.assertEqual(update["payload"]["status"], "STARTED")
                self.assertEqual(update["payload"]["sim_tick"], 0)
                self.assertGreater(update["payload"]["ends_tick"], 0)

    def test_scenario_replacement_and_expiry_publish_ended(self) -> None:
        broadcaster = _RecordingBroadcaster()
        runtime = SimulationRuntime(broadcaster)
        runtime.scenario("NEWS_SHOCK")
        runtime.simulation_loop.cfg.scenarios.drought.duration_ticks = 2
        runtime.scenario("LIQUIDITY_DROUGHT")
        updates = [payload for event, payload in broadcaster.events if event == "scenario_update"]
        self.assertEqual([(item["scenario"], item["status"]) for item in updates], [
            ("NEWS_SHOCK", "STARTED"),
            ("NEWS_SHOCK", "ENDED"),
            ("LIQUIDITY_DROUGHT", "STARTED"),
        ])
        runtime.start()
        runtime.tick()
        updates = [payload for event, payload in broadcaster.events if event == "scenario_update"]
        self.assertEqual(updates[-1]["scenario"], "LIQUIDITY_DROUGHT")
        self.assertEqual(updates[-1]["status"], "ENDED")
        self.assertEqual(updates[-1]["sim_tick"], 2)
        self.assertIsNone(runtime.simulation_loop.scenario_status())

    def test_five_tick_impact_is_published_on_order_update(self) -> None:
        broadcaster = _RecordingBroadcaster()
        runtime = SimulationRuntime(broadcaster)
        order = runtime.submit(OrderRequest(side="BUY", type="MARKET", quantity=110))
        self.assertNotIn("impact_ticks_5", [
            payload for event, payload in broadcaster.events if event == "order_update"
        ][-1])
        runtime.start()
        for _ in range(3):
            runtime.tick()
        updates = [payload for event, payload in broadcaster.events
                   if event == "order_update" and "impact_ticks_5" in payload]
        self.assertEqual(len(updates), 1)
        self.assertEqual(updates[0]["order_id"], order.order_id)
        self.assertEqual(updates[0]["taker_order_id"], order.order_id)
        self.assertEqual(updates[0]["impact_ticks_5"],
                         runtime.simulation_loop.get_order_metrics(order.order_id).impact_ticks_5)

    def test_merged_agents_move_the_real_book_and_publish_metrics(self) -> None:
        broadcaster = _RecordingBroadcaster()
        runtime = SimulationRuntime(broadcaster)
        initial = runtime.market()
        self.assertEqual(initial.mode, "simulation")
        self.assertEqual(len(initial.bids), 10)
        self.assertEqual(str(initial.asks[0].price), "100.07")

        runtime.start()
        for _ in range(10):
            runtime.tick()
        self.assertEqual(runtime.simulation_loop.tick, 20)
        self.assertTrue(runtime.simulation_loop.recent_trades)
        self.assertIn("trade", [event for event, _ in broadcaster.events])
        self.assertIn("book_snapshot", [event for event, _ in broadcaster.events])
        metrics = [payload for event, payload in broadcaster.events if event == "metrics_update"]
        self.assertTrue(metrics)
        self.assertIsInstance(metrics[-1]["vwap"], str)
        self.assertRegex(metrics[-1]["vwap"], r"^\d+\.\d{3}$")
        self.assertIsInstance(metrics[-1]["depth_bid_top5"], int)

    def test_user_order_uses_simulation_engine_and_reset_reseeds(self) -> None:
        broadcaster = _RecordingBroadcaster()
        runtime = SimulationRuntime(broadcaster)
        original_run = runtime.run_id
        order = runtime.submit(OrderRequest(side="BUY", type="MARKET", quantity=110))
        self.assertEqual(order.status, "FILLED")
        self.assertEqual([(str(fill.price), fill.quantity) for fill in order.fills],
                         [("100.07", 60), ("100.10", 50)])
        self.assertEqual(len(runtime.simulation_loop.recent_trades), 2)
        self.assertEqual(str(runtime.market().asks[0].price), "100.10")
        runtime.reset()
        self.assertNotEqual(runtime.run_id, original_run)
        self.assertEqual(str(runtime.market().asks[0].price), "100.07")
        self.assertIsNone(runtime.get_order(order.order_id))


if __name__ == "__main__":
    unittest.main()
