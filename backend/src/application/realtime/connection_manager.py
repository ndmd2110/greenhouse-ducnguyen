"""Phase 12: connection manager for the dashboard WebSocket (`WS /api/ws`).

It only keeps the list of open browser sockets and sends JSON to them. It does not know about
readings, alerts or commands: the dashboard subscriber on the EventBus decides what to send.

Publishers run in sync code (request thread pool, sampler thread, MQTT thread), while sockets
live on the server's event loop. `publish()` is therefore thread-safe: it hands the message to
the loop that was bound at startup.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Optional

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        """Called once from the app lifespan so other threads can schedule broadcasts."""
        self._loop = loop

    @property
    def client_count(self) -> int:
        return len(self._clients)

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._clients.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self._clients.discard(websocket)

    async def broadcast(self, message: dict[str, Any]) -> None:
        for websocket in list(self._clients):
            try:
                await websocket.send_json(message)
            except Exception:
                # A closed tab must not break the broadcast for everyone else.
                self.disconnect(websocket)

    def publish(self, message: dict[str, Any]) -> None:
        """Fire-and-forget broadcast that is safe to call from any thread."""
        if not self._clients or self._loop is None or self._loop.is_closed():
            return  # nobody is listening (or no server loop, e.g. unit tests)
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is self._loop:
            self._loop.create_task(self.broadcast(message))
        else:
            asyncio.run_coroutine_threadsafe(self.broadcast(message), self._loop)


# One hub per process, shared by every per-request EventBus (see event_wiring.py).
dashboard_hub = ConnectionManager()
