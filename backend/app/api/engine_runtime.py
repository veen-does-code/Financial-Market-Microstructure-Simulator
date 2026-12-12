"""M3 adapter for M1's merged matching engine.

The engine owns every fill and book mutation. This adapter only validates the
transport boundary, converts integer ticks and publishes its results.
"""

import asyncio
import os
from dataclasses import asdict, replace
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from app.analytics.fill_explanation import FillExplanation, describe_fill
from app.analytics.metrics import order_metrics
from app.analytics.narration import narrate
from app.engine import ExecutionTrace, Engine, NewOrder, SubmitResult, TICK_SIZE
from app.engine.order import Order as EngineOrder
from app.models.schemas import (
    Fill,
    MarketView,
    OrderRequest,
    OrderStatus,
    OrderView,
    PriceLevel,
    ScenarioName,
    SimulationStatus,
    SimulationView,
)
from app.realtime.broadcaster import Broadcaster


def display_price(ticks: int | float | None) -> Decimal | None:
    if ticks is None:
        return None
    value = Decimal(str(ticks)).normalize() if isinstance(ticks, float) else Decimal(ticks)
    return value * TICK_SIZE


class EngineRuntime:
    mode = "engine"

    def __init__(self, broadcaster: Broadcaster, seed_book: bool = True) -> None:
        self.broadcaster = broadcaster
        self.engine = Engine()
        self.run_id = str(uuid4())
        self.status = SimulationStatus.PAUSED
        self.speed = 1.0
        self.tick_no = 0
        self._tick_fraction = 0.0
        self._dirty = True
        self._user_orders: dict[str, OrderRequest] = {}
        self._fills: dict[str, list[Fill]] = {}
        self._details: dict[str, FillExplanation] = {}
        self._narrations: set[asyncio.Task] = set()
        self._pending: dict[str, ExecutionTrace] = {}
        if seed_book:
            self._seed_book()

    def _seed_book(self) -> None:
        self.engine.reset([
            NewOrder("seed", "BUY", "LIMIT", 120, 9995, 0),
            NewOrder("seed", "BUY", "LIMIT", 80, 9990, 0),
            NewOrder("seed", "SELL", "LIMIT", 100, 10005, 0),
            NewOrder("seed", "SELL", "LIMIT", 75, 10010, 0),
        ])

    def market(self) -> MarketView:
        snapshot = self.engine.snapshot(depth=10)
        return MarketView(
            run_id=self.run_id,
            mode=self.mode,
            simulation_status=self.status,
            speed=self.speed,
            bids=[PriceLevel(price=display_price(level.price), quantity=level.quantity)
                  for level in snapshot.bids],
            asks=[PriceLevel(price=display_price(level.price), quantity=level.quantity)
                  for level in snapshot.asks],
            spread=display_price(snapshot.spread),
            last_trade_price=display_price(snapshot.last_trade_price),
        )

    def snapshot_event(self) -> dict:
        return self.broadcaster.envelope(
            "book_snapshot", self.run_id, self.market().model_dump(mode="json")
        )

    @staticmethod
    def _status(order: EngineOrder) -> OrderStatus:
        if order.status == "OPEN":
            return OrderStatus.ACCEPTED
        if order.status == "CANCELLED" and order.type == "MARKET" and not order.filled_qty:
            return OrderStatus.UNFILLED
        return OrderStatus(order.status)

    def _order_view(self, order: EngineOrder) -> OrderView:
        request = self._user_orders[order.id]
        detail = self._details.get(order.id)
        return OrderView(
            explanation=detail.text if detail else None,
            fill_explanation=detail,
            order_id=order.id,
            run_id=self.run_id,
            symbol=request.symbol,
            side=request.side,
            type=request.type,
            quantity=order.quantity,
            limit_price=display_price(order.price),
            filled_quantity=order.filled_qty,
            remaining_quantity=order.quantity - order.filled_qty,
            status=self._status(order),
            fills=list(self._fills.get(order.id, [])),
        )

    def submit(self, request: OrderRequest) -> OrderView:
        price = int(request.limit_price / TICK_SIZE) if request.limit_price is not None else None
        last = self.engine.snapshot(1).last_trade_price
        result = self.engine.submit(NewOrder(
            owner="user", side=request.side, type=request.type,
            quantity=request.quantity, price=price, sim_tick=self.tick_no,
        ))
        self._details[result.order.id] = describe_fill(
            result.trace, order_metrics(result.trace, last), pending=False
        )
        view = self._publish_result(result, request)
        assert view is not None
        return view

    def _publish_explanation(self, order_id: str) -> None:
        detail = self._details[order_id]
        self.broadcaster.publish("fill_explanation", self.run_id, asdict(detail))
        # One optional call after settlement. Don't queue work under load or
        # spend a request on a pending measurement that will soon be replaced.
        if (detail.impact_status == "pending" or not detail.order_metrics["filled_qty"]
                or not os.getenv("FEATHERLESS_API_KEY") or len(self._narrations) >= 3):
            return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return  # Synchronous engine use has no background transport.
        task = loop.create_task(self._narrate(self.run_id, detail))
        self._narrations.add(task)
        task.add_done_callback(self._narrations.discard)

    async def _narrate(self, run_id: str, detail: FillExplanation) -> None:
        text = await narrate(detail.text, detail.numbers)
        if not text or self.run_id != run_id or self._details.get(detail.order_id) is not detail:
            return
        updated = replace(detail, narrated=text)
        self._details[detail.order_id] = updated
        self.broadcaster.publish("fill_explanation", run_id, asdict(updated))

    def _clear_explanations(self) -> None:
        for task in self._narrations:
            task.cancel()
        self._narrations.clear()
        self._details.clear()
        self._pending.clear()

    def _publish_result(self, result: SubmitResult, request: OrderRequest | None) -> OrderView | None:
        if request is not None:
            self._user_orders[result.order.id] = request
            self._fills[result.order.id] = []
        now = datetime.now(timezone.utc).isoformat()
        maker_updates: set[str] = set()
        for trade, trace_fill in zip(result.trades, result.trace.fills, strict=True):
            fill = Fill(
                trade_id=trade.id, resting_order_id=trace_fill.maker_order_id,
                price=display_price(trade.price), quantity=trade.quantity,
                sequence=trace_fill.step,
            )
            if request is not None:
                self._fills[result.order.id].append(fill)
            if trade.maker_order_id in self._user_orders:
                maker_fills = self._fills.setdefault(trade.maker_order_id, [])
                maker_fills.append(fill.model_copy(update={"sequence": len(maker_fills) + 1}))
                maker_updates.add(trade.maker_order_id)
            self.broadcaster.publish("trade", self.run_id, {
                "trade_id": trade.id,
                "taker_order_id": trade.taker_order_id,
                "maker_order_id": trade.maker_order_id,
                "price": str(display_price(trade.price)),
                "quantity": trade.quantity,
                "side": str(trade.taker_side),
                "symbol": request.symbol if request is not None else "DEMO",
                "timestamp": now,
            })
        for maker_id in maker_updates:
            maker = self.engine.get_order(maker_id)
            if maker is not None:
                self.broadcaster.publish(
                    "order_update", self.run_id, self._order_view(maker).model_dump(mode="json")
                )
        view = self._order_view(result.order) if request is not None else None
        if view is not None:
            self.broadcaster.publish("order_update", self.run_id, view.model_dump(mode="json"))
            self._publish_explanation(view.order_id)
        self._dirty = True
        return view

    def get_order(self, order_id: str) -> OrderView | None:
        if order_id not in self._user_orders:
            return None
        order = self.engine.get_order(order_id)
        return self._order_view(order) if order is not None else None

    def cancel(self, order_id: str) -> OrderView | None:
        if order_id not in self._user_orders:
            return None
        result = self.engine.cancel(order_id)
        if result.rejected is not None:
            raise ValueError(f"Order is no longer cancellable: {result.rejected}")
        assert result.order is not None
        view = self._order_view(result.order)
        self.broadcaster.publish("order_update", self.run_id, view.model_dump(mode="json"))
        self._dirty = True
        return view

    def simulation(self) -> SimulationView:
        return SimulationView(run_id=self.run_id, status=self.status, speed=self.speed)

    def start(self) -> SimulationView:
        self.status = SimulationStatus.RUNNING
        return self.simulation()

    def pause(self) -> SimulationView:
        self.status = SimulationStatus.PAUSED
        self._dirty = True
        return self.simulation()

    def reset(self) -> SimulationView:
        self.run_id = str(uuid4())
        self.status = SimulationStatus.PAUSED
        self.speed = 1.0
        self.tick_no = 0
        self._tick_fraction = 0.0
        self._user_orders.clear()
        self._fills.clear()
        self._clear_explanations()
        self._seed_book()
        self._dirty = False
        self.broadcaster.publish("book_snapshot", self.run_id, self.market().model_dump(mode="json"))
        return self.simulation()

    def set_speed(self, multiplier: float) -> SimulationView:
        self.speed = multiplier
        self._dirty = True
        return self.simulation()

    def scenario(self, name: ScenarioName) -> None:
        raise NotImplementedError(f"{name} requires M2's simulation integration")

    def tick(self) -> None:
        if self.status is SimulationStatus.RUNNING:
            self._tick_fraction += self.speed
            whole_ticks = int(self._tick_fraction)
            self._tick_fraction -= whole_ticks
            self.tick_no += whole_ticks
        if self.status is SimulationStatus.RUNNING or self._dirty:
            self.broadcaster.publish(
                "book_snapshot", self.run_id, self.market().model_dump(mode="json")
            )
            self._dirty = False
