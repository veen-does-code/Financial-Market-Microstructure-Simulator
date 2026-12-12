"""Control responses must reach socket observers even when the clock stops."""

import asyncio

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client(monkeypatch):
    async def manual_clock(runtime):
        await asyncio.Event().wait()

    monkeypatch.setattr("app.main._market_loop", manual_clock)
    with TestClient(create_app("simulation")) as session:
        yield session


def snapshots(client, *sockets):
    runtime = client.app.state.runtime
    # A queue boundary makes missing updates fail instead of blocking a read.
    client.portal.call(runtime.broadcaster.publish, "test_end", runtime.run_id, {})
    for socket in sockets:
        books = []
        while (event := socket.receive_json())["event"] != "test_end":
            if event["event"] == "book_snapshot":
                assert event["run_id"] == runtime.run_id
                books.append(event["payload"])
        yield books


def test_flash_crash_pause_supersedes_queued_running_snapshot(client):
    runtime = client.app.state.runtime
    with (client.websocket_connect("/ws/market") as first,
          client.websocket_connect("/ws/market") as second):
        client.post("/api/v1/simulation/start").raise_for_status()
        client.post("/api/v1/scenarios/FLASH_CRASH").raise_for_status()
        client.portal.call(runtime.tick)
        tick = runtime.simulation_loop.tick
        response = client.post("/api/v1/simulation/pause").json()
        assert response["status"] == "PAUSED"
        client.portal.call(runtime.tick)
        client.portal.call(runtime.tick)
        assert runtime.simulation_loop.tick == tick
        for books in snapshots(client, first, second):
            assert [b["simulation_status"] for b in books] == ["PAUSED", "RUNNING", "PAUSED"]
            assert books[-1] == client.get("/api/v1/market").json()


def test_paused_speed_changes_publish_once_without_advancing(client):
    runtime = client.app.state.runtime
    client.portal.call(runtime.tick)  # consume the initial dirty state
    with client.websocket_connect("/ws/market") as socket:
        assert socket.receive_json()["payload"]["speed"] == 1
        for speed in (0.5, 5):
            result = client.post("/api/v1/simulation/speed", json={"multiplier": speed})
            assert result.json()["speed"] == speed
            client.portal.call(runtime.tick)
            client.portal.call(runtime.tick)
            books = next(snapshots(client, socket))
            assert [(b["speed"], b["simulation_status"]) for b in books] == [(speed, "PAUSED")]
            assert runtime.simulation_loop.tick == 0
