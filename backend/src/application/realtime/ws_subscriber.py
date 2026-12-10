"""Phase 12: Observer subscriber that relays EventBus events to the dashboard WebSocket.

This is just another subscriber on the same bus as Phase 11. It does not insert alerts,
decide irrigation or run commands; it only turns events into `{ "type", "payload" }` JSON.
`reading.created` only ever arrives here when tracking is on, because ReadingIngest does not
publish for untracked devices.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional, Protocol
from uuid import UUID

from src.domain.events.bus import EventBus
from src.domain.events.events import ActuatorStateChanged, AlertCreated, ReadingCreated

READING_CREATED = "reading.created"
ACTUATOR_STATE_CHANGED = "actuator.state_changed"
ALERT_CREATED = "alert.created"


class MessagePublisher(Protocol):
    def publish(self, message: dict[str, Any]) -> None: ...


def _id(value: Optional[UUID]) -> Optional[str]:
    return str(value) if value is not None else None


def _time(value: datetime) -> str:
    return value.isoformat()


class DashboardSubscriber:
    def __init__(self, hub: MessagePublisher) -> None:
        self._hub = hub

    def register(self, bus: EventBus) -> None:
        bus.subscribe(ReadingCreated, self.on_reading)
        bus.subscribe(ActuatorStateChanged, self.on_state)
        bus.subscribe(AlertCreated, self.on_alert)

    def on_reading(self, event: ReadingCreated) -> None:
        payload: dict[str, Any] = {
            "device_id": _id(event.device_id),
            "value": event.value,
            "unit": event.unit,
            "source": event.source,
            "recorded_at": _time(event.recorded_at),
            "location_id": _id(event.location_id),
        }
        if event.zone_id is not None:
            payload["zone_id"] = _id(event.zone_id)
        self._hub.publish({"type": READING_CREATED, "payload": payload})

    def on_state(self, event: ActuatorStateChanged) -> None:
        self._hub.publish(
            {
                "type": ACTUATOR_STATE_CHANGED,
                "payload": {
                    "device_id": _id(event.device_id),
                    "previous_state": event.previous_state,
                    "state": event.state,
                    "location_id": _id(event.location_id),
                    "zone_id": _id(event.zone_id),
                },
            }
        )

    def on_alert(self, event: AlertCreated) -> None:
        payload: dict[str, Any] = {
            "id": _id(event.alert_id),
            "severity": event.severity,
            "message": event.message,
            "event_type": event.alert_event_type,
            "device_id": _id(event.device_id),
            "location_id": _id(event.location_id),
            "created_at": _time(event.created_at),
        }
        if event.zone_id is not None:
            payload["zone_id"] = _id(event.zone_id)
        self._hub.publish({"type": ALERT_CREATED, "payload": payload})
