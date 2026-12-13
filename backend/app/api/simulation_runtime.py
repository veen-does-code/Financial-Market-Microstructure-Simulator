"""M3 transport adapter for M2's merged tick loop and metrics."""

import os
from dataclasses import asdict
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4

from app.analytics.fill_explanation import describe_fill
from app.analytics.metrics import market_metrics, order_metrics
from app.api.engine_runtime import EngineRuntime, display_price
from app.engine import NewOrder, TICK_SIZE
from app.models.schemas import (
    OrderRequest, OrderView, ScenarioName, ScenarioView, SimulationStatus, SimulationView,
)
from app.realtime.broadcaster import Broadcaster
from app.simulation.clock import Simulation
from app.simulation.config import SimConfig
from app.simulation.scenarios import ScenarioEvent


def _price_text(ticks: int | float | None) -> str | None:
    value = display_price(ticks)
    if value is None:
        return None
    return format(value, ".2f" if value.as_tuple().exponent >= -2 else "f")


class SimulationRuntime(EngineRuntime):
    mode = "simulation"

    def __init__(self, broadcaster: Broadcaster) -> None:
        super().__init__(broadcaster, seed_book=False)
        config = SimConfig(seed=int(os.getenv("SIMULATION_SEED", "42")))
        self.simulation_loop = Simulation(self.engine, config)
        self._dirty = True

    def submit(self, request: OrderRequest) -> OrderView:
        price = int(request.limit_price / TICK_SIZE) if request.limit_price is not None else None
        last = self.engine.snapshot(1).last_trade_price
        result = self.simulation_loop.submit_external(NewOrder(
            owner="user", side=request.side, type=request.type,
            quantity=request.quantity, price=price, sim_tick=self.simulation_loop.tick,
        ))
        oid = result.order.id
        metrics = self.simulation_loop.get_order_metrics(oid)
        if metrics is not None:
            self._pending[oid] = result.trace
        self._details[oid] = describe_fill(
            result.trace, metrics or order_metrics(result.trace, last), pending=metrics is not None
        )
        view = self._publish_result(result, request)
        assert view is not None
        self._publish_metrics()
        return view

    def cancel(self, order_id: str) -> OrderView | None:
        view = super().cancel(order_id)
        if view is not None:
            self._publish_metrics()
        return view

    def reset(self) -> SimulationView:
        self.run_id = str(uuid4())
        self.status = SimulationStatus.PAUSED
        self.speed = 1.0
        self._tick_fraction = 0.0
        self._user_orders.clear()
        self._fills.clear()
        self._clear_explanations()
        self.simulation_loop.reset()
        self._dirty = False
        self.broadcaster.publish("book_snapshot", self.run_id, self.market().model_dump(mode="json"))
        self._publish_metrics()
        return self.simulation()

    def scenario(self, name: ScenarioName) -> ScenarioView:
        for event in self.simulation_loop.start_scenario(name):
            self._publish_scenario_event(event)
        return ScenarioView(run_id=self.run_id, scenario=name, status="STARTED")

    def _publish_scenario_event(self, event: ScenarioEvent) -> None:
        self.broadcaster.publish("scenario_update", self.run_id, {
            "run_id": self.run_id,
            "scenario": event.name,
            "status": event.state,
            "sim_tick": event.sim_tick,
            "ends_tick": event.ends_tick,
        })

    def metrics_payload(self) -> dict:
        snapshot = self.engine.snapshot(depth=10)
        metrics = market_metrics(snapshot, list(self.simulation_loop.recent_trades))
        payload = asdict(metrics)
        for field in ("best_bid", "best_ask", "mid", "spread", "last_trade_price", "vwap_window"):
            payload[field] = _price_text(payload[field])
        raw_vwap = payload["vwap_window"]
        payload["vwap"] = (
            str(Decimal(raw_vwap).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP))
            if raw_vwap is not None else None
        )  # Frontend summary field, rounded to 0.001 price units.
        return payload

    def _publish_metrics(self) -> None:
        self.broadcaster.publish("metrics_update", self.run_id, self.metrics_payload())

    def tick(self) -> None:
        if self.status is SimulationStatus.RUNNING:
            self._tick_fraction += self.simulation_loop.cfg.ticks_per_second * 0.2 * self.speed
            whole_ticks = int(self._tick_fraction)
            self._tick_fraction -= whole_ticks
            for _ in range(whole_ticks):
                step = self.simulation_loop.step()
                for result in step.results:
                    self._publish_result(result, None)
                for event in step.scenario_events:
                    self._publish_scenario_event(event)
                for metrics in step.impact_updates:
                    oid = metrics.taker_order_id
                    trace = self._pending.pop(oid, None)
                    if trace is None:
                        continue
                    self._details[oid] = describe_fill(trace, metrics, pending=False)
                    order = self.get_order(oid)
                    if order is not None:
                        payload = order.model_dump(mode="json")
                        payload["taker_order_id"] = metrics.taker_order_id
                        payload["impact_ticks_5"] = metrics.impact_ticks_5
                        self.broadcaster.publish("order_update", self.run_id, payload)
                        self._publish_explanation(oid)
            self._dirty = True
        if self.status is SimulationStatus.RUNNING or self._dirty:
            self.broadcaster.publish(
                "book_snapshot", self.run_id, self.market().model_dump(mode="json")
            )
            self._publish_metrics()
            self._dirty = False
