"""Backpressure and reconnect behavior for the live market stream."""

import asyncio
from importlib import import_module

from fastapi.testclient import TestClient

from app.main import create_app
from app.realtime.broadcaster import Broadcaster


class _SlowSocket:
    def __init__(self) -> None:
        self.release = asyncio.Event()
        self.sent = []
        self.close_codes = []

    async def send_json(self, message):
        await self.release.wait()
        self.sent.append(message)

    async def close(self, code):
        self.close_codes.append(code)


class _FailingSocket(_SlowSocket):
    async def send_json(self, message):
        raise OSError("peer disconnected")


def test_slow_client_keeps_latest_state_and_every_trade_and_order():
    async def exercise():
        broadcaster = Broadcaster(queue_size=3)
        socket = _SlowSocket()
        client = broadcaster.register(socket, broadcaster.envelope("book_snapshot", "run", {"seq": 0}))
        await asyncio.sleep(0)  # Writer holds the initial snapshot while the queue fills.
        broadcaster.publish("metrics_update", "run", {"seq": 1})
        for seq in range(2, 5):
            broadcaster.publish("book_snapshot", "run", {"seq": seq})
        broadcaster.publish("trade", "run", {"trade_id": "t1"})
        broadcaster.publish("order_update", "run", {"order_id": "o1"})
        socket.release.set()
        await asyncio.sleep(0.01)
        assert [item["event"] for item in socket.sent] == [
            "book_snapshot", "book_snapshot", "trade", "order_update",
        ]
        assert socket.sent[1]["payload"]["seq"] == 4
        assert socket.close_codes == []
        broadcaster.unregister(client)

    asyncio.run(exercise())


def test_critical_event_overflow_closes_client_for_reconnect():
    async def exercise():
        broadcaster = Broadcaster(queue_size=2)
        socket = _SlowSocket()
        client = broadcaster.register(socket, broadcaster.envelope("book_snapshot", "run", {}))
        await asyncio.sleep(0)
        broadcaster.publish("trade", "run", {"trade_id": "t1"})
        broadcaster.publish("order_update", "run", {"order_id": "o1"})
        broadcaster.publish("trade", "run", {"trade_id": "t2"})
        await asyncio.sleep(0)
        assert client not in broadcaster._clients
        assert socket.close_codes == [1013]
        socket.release.set()

    asyncio.run(exercise())


def test_failed_writer_is_removed_and_socket_is_closed():
    async def exercise():
        broadcaster = Broadcaster()
        socket = _FailingSocket()
        client = broadcaster.register(socket, broadcaster.envelope("book_snapshot", "run", {}))
        await asyncio.sleep(0.01)
        assert client not in broadcaster._clients
        assert socket.close_codes == [1011]

    asyncio.run(exercise())


def test_one_engine_one_loop_and_reconnect_gets_current_snapshot(monkeypatch, tmp_path):
    main = import_module("app.main")
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<html>Live simulator</html>", encoding="utf-8")
    monkeypatch.setattr(main, "FRONTEND_DIST", dist)
    started = []

    async def controlled_loop(runtime):
        started.append(runtime)
        await asyncio.Event().wait()

    monkeypatch.setattr(main, "_market_loop", controlled_loop)
    app = create_app("simulation")
    runtime = app.state.runtime
    assert runtime.engine is runtime.simulation_loop.engine
    with TestClient(app) as client:
        assert client.get("/").text == "<html>Live simulator</html>"
        assert client.get("/health").json() == {"status": "ok"}
        with client.websocket_connect("/ws/market") as first:
            before = first.receive_json()
            assert before["event"] == "book_snapshot"
            assert len(before["payload"]["bids"]) <= 10
            assert len(before["payload"]["asks"]) <= 10
        client.post("/api/v1/simulation/reset").raise_for_status()
        with client.websocket_connect("/ws/market") as second:
            after = second.receive_json()
            assert after["event"] == "book_snapshot"
            assert after["run_id"] != before["run_id"]
            assert after["payload"] == client.get("/api/v1/market").json()
        assert started == [runtime]
