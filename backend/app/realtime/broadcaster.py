"""Fan out JSON events without making the engine depend on WebSockets."""

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from fastapi import WebSocket

from app.models.schemas import EventEnvelope


@dataclass(eq=False)
class _Client:
    socket: WebSocket
    queue: asyncio.Queue[dict[str, Any]]
    writer: asyncio.Task[None]


class Broadcaster:
    def __init__(self, queue_size: int = 256) -> None:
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
            for message in initial_events:
                await socket.send_json(message)
            while True:
                await socket.send_json(await queue.get())
        except (RuntimeError, OSError):
            pass

    def unregister(self, client: _Client) -> None:
        self._clients.discard(client)
        client.writer.cancel()

    def publish(self, event: str, run_id: str, payload: dict[str, Any]) -> None:
        message = self.envelope(event, run_id, payload)
        for client in tuple(self._clients):
            try:
                client.queue.put_nowait(message)
            except asyncio.QueueFull:
                # Disconnect rather than silently dropping trade or order events.
                self.unregister(client)
                asyncio.create_task(client.socket.close(code=1013))
