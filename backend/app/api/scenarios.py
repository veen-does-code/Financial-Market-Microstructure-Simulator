"""Scenario trigger route."""

from fastapi import APIRouter, Request

from app.models.schemas import ScenarioName, ScenarioView


router = APIRouter(prefix="/api/v1/scenarios", tags=["scenarios"])


@router.post("/{name}", response_model=ScenarioView)
async def trigger_scenario(name: ScenarioName, request: Request) -> ScenarioView:
    return request.app.state.runtime.scenario(name)
