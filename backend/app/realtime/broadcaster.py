"""Fan out JSON events without making the engine depend on WebSockets."""

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect

from app.models.schemas import EventEnvelope


@dataclass(eq=False)
class _Client:
    socket: WebSocket
    queue: asyncio.Queue[dict[str, Any]]
    writer: asyncio.Task[None]


class Broadcaster:
    def __init__(self, queue_size: int = 256) -> None:
        if queue_size < 1:
            raise ValueError("queue_size must be positive")
        self._clients: set[_Client] = set()
        self._queue_size = queue_size

    @staticmethod
    def envelope(event: str, run_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return EventEnvelope(
            event=event,
            timestamp=datetime.now(timezone.utc),
            run_id=run_id,
            payload=payload,
        ).model_dump(mode="json")

    def register(self, socket: WebSocket, snapshot: dict[str, Any], *initial_events: dict[str, Any]) -> _Client:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(self._queue_size)
        client = _Client(socket, queue, asyncio.create_task(self._write(socket, queue, snapshot, *initial_events)))
        self._clients.add(client)
        return client

    async def _write(self, socket: WebSocket, queue: asyncio.Queue[dict[str, Any]], *initial_events: dict[str, Any]) -> None:
        try:
            # Send the connection snapshot and its metrics before queued updates.
            for message in initial_events:
                await socket.send_json(message)
            while True:
                message = await queue.get()
                try:
                    await socket.send_json(message)
                finally:
                    queue.task_done()
        except (RuntimeError, OSError, WebSocketDisconnect):
            # Let the browser reconnect and receive a fresh full snapshot.
            try:
                await socket.close(code=1011)
            except (RuntimeError, OSError, WebSocketDisconnect):
                pass
        finally:
            # A failed send must not leave a dead socket registered forever.
            for client in tuple(self._clients):
                if client.socket is socket:
                    self._clients.discard(client)

    def unregister(self, client: _Client) -> None:
        self._clients.discard(client)
        client.writer.cancel()

    @staticmethod
    def _discard_old_state(queue: asyncio.Queue[dict[str, Any]]) -> bool:
        """Make room for a fresh event without losing trades or order updates."""
        pending = []
        for _ in range(queue.qsize()):
            pending.append(queue.get_nowait())
            queue.task_done()
        stale = next((i for i, item in enumerate(pending)
                      if item["event"] in ("book_snapshot", "metrics_update")), None)
        if stale is not None:
            pending.pop(stale)
        for item in pending:
            queue.put_nowait(item)
        return stale is not None

    def publish(self, event: str, run_id: str, payload: dict[str, Any]) -> None:
        message = self.envelope(event, run_id, payload)
        for client in tuple(self._clients):
            try:
                if client.queue.full() and not self._discard_old_state(client.queue):
                    raise asyncio.QueueFull
                client.queue.put_nowait(message)
            except asyncio.QueueFull:
                # Disconnect rather than silently dropping trade or order events.
                self.unregister(client)
                asyncio.create_task(client.socket.close(code=1013))
