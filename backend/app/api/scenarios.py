"""Scenario trigger route."""

from fastapi import APIRouter, HTTPException, Request

from app.models.schemas import ScenarioName, ScenarioView


router = APIRouter(prefix="/api/v1/scenarios", tags=["scenarios"])


@router.post("/{name}", response_model=ScenarioView)
async def trigger_scenario(name: ScenarioName, request: Request) -> ScenarioView:
    try:
        return request.app.state.runtime.scenario(name)
    except NotImplementedError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
