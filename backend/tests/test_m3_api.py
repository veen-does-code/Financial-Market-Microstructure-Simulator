"""M3 contract checks that run with pytest or the standard unittest runner."""

import unittest

from fastapi.testclient import TestClient

from app.main import create_app


class BackendContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client_context = TestClient(create_app())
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


if __name__ == "__main__":
    unittest.main()
