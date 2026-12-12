"""Fixture-backed runtime for frontend contract testing.

The stub never creates fills or changes book prices. It is a transport contract
for the frontend, not an exchange simulation.
"""

import json
from pathlib import Path
from uuid import uuid4

from app.models.schemas import (
    EventEnvelope,
    MarketView,
    OrderRequest,
    OrderStatus,
    OrderType,
    OrderView,
    PriceLevel,
    ScenarioName,
    ScenarioView,
    SimulationStatus,
    SimulationView,
)
from app.realtime.broadcaster import Broadcaster


FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "ws_events.json"


class StubRuntime:
    mode = "stub"

    def __init__(self, broadcaster: Broadcaster) -> None:
        self.broadcaster = broadcaster
        self.run_id = str(uuid4())
        self.status = SimulationStatus.PAUSED
        self.speed = 1.0
        self.orders: dict[str, OrderView] = {}
        self._sample_sent = False
        self._fixture_events = [
            EventEnvelope.model_validate(event).model_dump(mode="json")
            for event in json.loads(FIXTURES.read_text(encoding="utf-8"))
        ]

    def market(self) -> MarketView:
        return MarketView(
            run_id=self.run_id,
            mode=self.mode,
            simulation_status=self.status,
            speed=self.speed,
            bids=[PriceLevel(price="99.95", quantity=120), PriceLevel(price="99.90", quantity=80)],
            asks=[PriceLevel(price="100.05", quantity=100), PriceLevel(price="100.10", quantity=75)],
            spread="0.10",
            last_trade_price="100.00",
        )

    def snapshot_event(self) -> dict:
        return self.broadcaster.envelope(
            "book_snapshot", self.run_id, self.market().model_dump(mode="json")
        )

    def submit(self, request: OrderRequest) -> OrderView:
        # The real engine will replace this. A market order cannot rest.
        status = OrderStatus.UNFILLED if request.type is OrderType.MARKET else OrderStatus.ACCEPTED
        order = OrderView(
            order_id=str(uuid4()),
            run_id=self.run_id,
            symbol=request.symbol,
            side=request.side,
            type=request.type,
            quantity=request.quantity,
            limit_price=request.limit_price,
            filled_quantity=0,
            remaining_quantity=request.quantity,
            status=status,
            explanation="Stub mode: matching engine is not connected.",
        )
        self.orders[order.order_id] = order
        self.broadcaster.publish("order_update", self.run_id, order.model_dump(mode="json"))
        return order

    def get_order(self, order_id: str) -> OrderView | None:
        return self.orders.get(order_id)

    def cancel(self, order_id: str) -> OrderView | None:
        order = self.orders.get(order_id)
        if order is None:
            return None
        if order.status is not OrderStatus.ACCEPTED:
            raise ValueError("Order is no longer cancellable")
        order = order.model_copy(update={"status": OrderStatus.CANCELLED})
        self.orders[order_id] = order
        self.broadcaster.publish("order_update", self.run_id, order.model_dump(mode="json"))
        return order

    def simulation(self) -> SimulationView:
        return SimulationView(run_id=self.run_id, status=self.status, speed=self.speed)

    def start(self) -> SimulationView:
        self.status = SimulationStatus.RUNNING
        if not self._sample_sent:
            self.emit_fixture_events()
            self._sample_sent = True
        return self.simulation()

    def pause(self) -> SimulationView:
        self.status = SimulationStatus.PAUSED
        return self.simulation()

    def reset(self) -> SimulationView:
        self.run_id = str(uuid4())
        self.status = SimulationStatus.PAUSED
        self.speed = 1.0
        self.orders.clear()
        self._sample_sent = False
        self.broadcaster.publish("book_snapshot", self.run_id, self.market().model_dump(mode="json"))
        return self.simulation()

    def set_speed(self, multiplier: float) -> SimulationView:
        self.speed = multiplier
        return self.simulation()

    def scenario(self, name: ScenarioName) -> ScenarioView:
        result = ScenarioView(run_id=self.run_id, scenario=name, status="STUB_ACKNOWLEDGED")
        self.broadcaster.publish("scenario_update", self.run_id, result.model_dump(mode="json"))
        return result

    def emit_fixture_events(self) -> None:
        for fixture in self._fixture_events:
            if fixture["event"] != "book_snapshot":
                payload = fixture["payload"].copy()
                if "run_id" in payload:
                    payload["run_id"] = self.run_id
                self.broadcaster.publish(fixture["event"], self.run_id, payload)

    def tick(self) -> None:
        if self.status is SimulationStatus.RUNNING:
            self.broadcaster.publish("book_snapshot", self.run_id, self.market().model_dump(mode="json"))
