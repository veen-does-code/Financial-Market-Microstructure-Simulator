"""FastAPI entry point (owner: M3).

Wiring plan: one engine instance, one asyncio simulation task, run with a single uvicorn worker.
"""
from fastapi import FastAPI

app = FastAPI(title="Financial Market Microstructure Simulator")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
