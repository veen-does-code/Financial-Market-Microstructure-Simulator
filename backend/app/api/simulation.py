"""Simulation controls and current market state."""

from fastapi import APIRouter, Request

from app.models.schemas import MarketView, SimulationView, SpeedRequest


router = APIRouter(prefix="/api/v1", tags=["simulation"])


@router.get("/market", response_model=MarketView)
async def market(request: Request) -> MarketView:
    return request.app.state.runtime.market()


@router.post("/simulation/start", response_model=SimulationView)
async def start(request: Request) -> SimulationView:
    return request.app.state.runtime.start()


@router.post("/simulation/pause", response_model=SimulationView)
async def pause(request: Request) -> SimulationView:
    return request.app.state.runtime.pause()


@router.post("/simulation/reset", response_model=SimulationView)
async def reset(request: Request) -> SimulationView:
    return request.app.state.runtime.reset()


@router.post("/simulation/speed", response_model=SimulationView)
async def speed(body: SpeedRequest, request: Request) -> SimulationView:
    return request.app.state.runtime.set_speed(body.multiplier)
