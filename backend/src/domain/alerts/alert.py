from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional
from uuid import UUID

SEVERITY_INFO = "info"
SEVERITY_WARNING = "warning"
SEVERITY_CRITICAL = "critical"

STATUS_ACTIVE = "active"
STATUS_RESOLVED = "resolved"


@dataclass(frozen=True)
class NewAlert:
    """What a subscriber asks the repository to insert."""

    location_id: Optional[UUID]
    zone_id: Optional[UUID]
    device_id: Optional[UUID]
    severity: str
    message: str
    event_type: str
    status: str = STATUS_ACTIVE


@dataclass(frozen=True)
class Alert:
    id: UUID
    location_id: Optional[UUID]
    zone_id: Optional[UUID]
    device_id: Optional[UUID]
    severity: str
    message: str
    event_type: str
    status: str
    created_at: datetime
    acknowledged_at: Optional[datetime] = None
