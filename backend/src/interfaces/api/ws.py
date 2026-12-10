"""Phase 12: `WS /api/ws` — the dashboard channel (browsers only, never a device channel).

The socket only receives. Messages come from DashboardSubscriber on the EventBus as
`{ "type": "reading.created" | "actuator.state_changed" | "alert.created", "payload": {...} }`.
Auth is a stub in course mode: every connection is accepted.
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from src.application.realtime.connection_manager import dashboard_hub

router = APIRouter(tags=["realtime"])


@router.websocket("/api/ws")
async def dashboard_socket(websocket: WebSocket) -> None:
    await dashboard_hub.connect(websocket)
    try:
        await websocket.send_json({"type": "hello", "payload": {"channel": "dashboard"}})
        while True:
            await websocket.receive_text()  # keeps the socket open; client messages are ignored
    except WebSocketDisconnect:
        pass
    finally:
        dashboard_hub.disconnect(websocket)
