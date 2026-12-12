"""FastAPI entry point and M3 transport wiring.

Run one uvicorn worker: the market state is process-local.
"""

import asyncio
import os
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api import orders, scenarios, simulation
from app.api.engine_runtime import EngineRuntime
from app.api.runtime import StubRuntime
from app.api.simulation_runtime import SimulationRuntime
from app.realtime.broadcaster import Broadcaster


MARKET_LOOP_INTERVAL_SECONDS = 0.2  # 5 book/metrics updates per second while running.
FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


async def _market_loop(runtime: StubRuntime | EngineRuntime | SimulationRuntime) -> None:
    """Advance the market and send capped snapshots on one event loop."""
    while True:
        await asyncio.sleep(MARKET_LOOP_INTERVAL_SECONDS)
        runtime.tick()


def create_app(mode: str | None = None) -> FastAPI:
    broadcaster = Broadcaster()
    selected_mode = mode or os.getenv("BACKEND_MODE", "simulation")
    if selected_mode not in ("simulation", "engine", "stub"):
        raise ValueError("BACKEND_MODE must be 'simulation', 'engine' or 'stub'")
    runtime = {
        "simulation": SimulationRuntime,
        "engine": EngineRuntime,
        "stub": StubRuntime,
    }[selected_mode](broadcaster)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        task = asyncio.create_task(_market_loop(runtime))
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

    # The deployment image contains the built frontend. Mount it last so API,
    # health, and WebSocket routes keep their own handlers and share one origin.
    if FRONTEND_DIST.is_dir():
        api.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")

    return api


app = create_app()
