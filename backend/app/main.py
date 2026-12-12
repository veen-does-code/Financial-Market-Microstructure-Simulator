"""FastAPI entry point and M3 transport wiring.

Run one uvicorn worker: the market state is process-local.
"""

import asyncio
import os
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.api import orders, scenarios, simulation
from app.api.runtime import StubRuntime
from app.models.schemas import SimulationStatus
from app.realtime.broadcaster import Broadcaster


async def _fixture_loop(runtime: StubRuntime) -> None:
    """Provide live contract samples while the engine and agents are pending."""
    while True:
        await asyncio.sleep(0.2)
        if runtime.status is SimulationStatus.RUNNING:
            runtime.broadcaster.publish(
                "book_snapshot", runtime.run_id, runtime.market().model_dump(mode="json")
            )


def create_app() -> FastAPI:
    broadcaster = Broadcaster()
    runtime = StubRuntime(broadcaster)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        task = asyncio.create_task(_fixture_loop(runtime))
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    api = FastAPI(title="Financial Market Microstructure Simulator", lifespan=lifespan)
    api.state.broadcaster = broadcaster
    api.state.runtime = runtime

    origins = [
        origin.strip()
        for origin in os.getenv("FRONTEND_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
        if origin.strip()
    ]
    api.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type"],
    )

    api.include_router(orders.router)
    api.include_router(simulation.router)
    api.include_router(scenarios.router)

    @api.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @api.websocket("/ws/market")
    async def market_socket(socket: WebSocket) -> None:
        await socket.accept()
        client = broadcaster.register(socket, runtime.snapshot_event())
        try:
            while True:
                await socket.receive_text()
        except WebSocketDisconnect:
            pass
        finally:
            broadcaster.unregister(client)

    return api


app = create_app()
