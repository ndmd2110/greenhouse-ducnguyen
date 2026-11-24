from __future__ import annotations

from typing import Optional, Protocol
from uuid import UUID

from src.domain.alerts.alert import SEVERITY_CRITICAL, SEVERITY_WARNING, Alert, NewAlert
from src.domain.actuators.state import ERROR
from src.domain.events.bus import EventBus
from src.domain.events.events import (
    ActuatorStateChanged,
    AlertCreated,
    CommandFailed,
    ReadingCreated,
    ThresholdCrossed,
)
from src.domain.locations.entity import Zone

MOISTURE_UNIT = "vwc"
THRESHOLD_MESSAGE = "Moisture below zone low"
STATE_ERROR_MESSAGE = "Actuator entered error"


class ZoneLookup(Protocol):
    def get_zone(self, zone_id: UUID) -> Optional[Zone]: ...


class AlertWriter(Protocol):
    def insert(self, alert: NewAlert) -> Alert: ...


class MoistureThresholdSubscriber:
    """ReadingCreated -> ThresholdCrossed when a vwc reading is strictly below its zone's low."""

    def __init__(self, bus: EventBus, zones: ZoneLookup) -> None:
        self._bus = bus
        self._zones = zones

    def register(self) -> None:
        self._bus.subscribe(ReadingCreated, self.on_reading)

    def on_reading(self, event: ReadingCreated) -> None:
        if event.unit != MOISTURE_UNIT or event.zone_id is None:
            return  # no zone -> no threshold, never invent one
        zone = self._zones.get_zone(event.zone_id)
        if zone is None or not event.value < zone.moisture_threshold_low:
            return
        self._bus.publish(
            ThresholdCrossed(
                device_id=event.device_id,
                location_id=event.location_id,
                zone_id=event.zone_id,
                moisture=event.value,
                threshold_low=zone.moisture_threshold_low,
            )
        )


class AlertPersistenceSubscriber:
    """Turns domain events into active `alerts` rows, then publishes AlertCreated (for Phase 12)."""

    def __init__(self, alerts: AlertWriter, bus: Optional[EventBus] = None) -> None:
        self._alerts = alerts
        self._bus = bus

    def register(self, bus: EventBus) -> None:
        self._bus = bus
        bus.subscribe(ThresholdCrossed, self.on_threshold)
        bus.subscribe(CommandFailed, self.on_command)
        bus.subscribe(ActuatorStateChanged, self.on_state)

    def on_threshold(self, event: ThresholdCrossed) -> None:
        self._insert(event, SEVERITY_WARNING, THRESHOLD_MESSAGE, ThresholdCrossed.event_type)

    def on_command(self, event: CommandFailed) -> None:
        self._insert(event, SEVERITY_WARNING, event.message, CommandFailed.event_type)

    def on_state(self, event: ActuatorStateChanged) -> None:
        if event.state != ERROR:
            return
        self._insert(event, SEVERITY_CRITICAL, STATE_ERROR_MESSAGE, ActuatorStateChanged.event_type)

    def _insert(self, event, severity: str, message: str, event_type: str) -> Alert:
        alert = self._alerts.insert(
            NewAlert(
                location_id=event.location_id,
                zone_id=event.zone_id,
                device_id=event.device_id,
                severity=severity,
                message=message,
                event_type=event_type,
            )
        )
        if self._bus is not None:
            self._bus.publish(
                AlertCreated(
                    alert_id=alert.id,
                    device_id=alert.device_id,
                    location_id=alert.location_id,
                    zone_id=alert.zone_id,
                    severity=alert.severity,
                    message=alert.message,
                    alert_event_type=alert.event_type,
                    created_at=alert.created_at,
                )
            )
        return alert
