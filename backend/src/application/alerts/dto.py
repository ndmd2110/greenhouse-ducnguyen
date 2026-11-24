from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel

from src.domain.alerts.alert import Alert

ALERT_STATUS_FILTERS = ("active", "resolved", "all")


class AlertDto(BaseModel):
    """GET /api/alerts row. acknowledged_at is stored but not returned in this phase."""

    id: UUID
    location_id: Optional[UUID] = None
    zone_id: Optional[UUID] = None
    device_id: Optional[UUID] = None
    severity: Literal["info", "warning", "critical"]
    message: str
    event_type: str
    status: Literal["active", "resolved"]
    created_at: datetime


def alert_to_dto(alert: Alert) -> AlertDto:
    return AlertDto(
        id=alert.id,
        location_id=alert.location_id,
        zone_id=alert.zone_id,
        device_id=alert.device_id,
        severity=alert.severity,  # type: ignore[arg-type]
        message=alert.message,
        event_type=alert.event_type,
        status=alert.status,  # type: ignore[arg-type]
        created_at=alert.created_at,
    )
