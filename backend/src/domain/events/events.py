"""Phase 11 domain events. Plain frozen dataclasses: no HTTP, no ORM.

`location_id` and `zone_id` are copied from the device at publish time and stay None
when the device is unassigned.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import ClassVar, Optional
from uuid import UUID


@dataclass(frozen=True)
class ReadingCreated:
    event_type: ClassVar[str] = "reading.created"

    device_id: Optional[UUID]
    value: float
    unit: str
    source: str
    recorded_at: datetime
    location_id: Optional[UUID] = None
    zone_id: Optional[UUID] = None


@dataclass(frozen=True)
class ThresholdCrossed:
    event_type: ClassVar[str] = "threshold.crossed"

    device_id: Optional[UUID]
    location_id: Optional[UUID]
    zone_id: Optional[UUID]
    moisture: float
    threshold_low: float


@dataclass(frozen=True)
class CommandFailed:
    event_type: ClassVar[str] = "command.failed"

    device_id: Optional[UUID]
    location_id: Optional[UUID]
    zone_id: Optional[UUID]
    command_type: str
    message: str


@dataclass(frozen=True)
class ActuatorStateChanged:
    event_type: ClassVar[str] = "state.changed"

    device_id: Optional[UUID]
    location_id: Optional[UUID]
    zone_id: Optional[UUID]
    previous_state: str
    state: str


@dataclass(frozen=True)
class AlertCreated:
    """Published after an alert row is inserted. Phase 12 fans this out over WebSocket."""

    event_type: ClassVar[str] = "alert.created"

    alert_id: UUID
    device_id: Optional[UUID]
    location_id: Optional[UUID]
    zone_id: Optional[UUID]
    severity: str
    message: str
    alert_event_type: str
    created_at: datetime
