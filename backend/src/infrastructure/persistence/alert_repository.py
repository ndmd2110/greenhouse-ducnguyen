from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.domain.alerts.alert import Alert, NewAlert
from src.infrastructure.persistence.models import AlertRow


def _aware(value: Optional[datetime]) -> Optional[datetime]:
    if value is None:
        return None
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def _to_alert(row: AlertRow) -> Alert:
    return Alert(
        id=row.id,
        location_id=row.location_id,
        zone_id=row.zone_id,
        device_id=row.device_id,
        severity=row.severity,
        message=row.message,
        event_type=row.event_type,
        status=row.status,
        created_at=_aware(row.created_at),
        acknowledged_at=_aware(row.acknowledged_at),
    )


class AlertRepository:
    """Only AlertPersistenceSubscriber writes here. Publishers never import this module."""

    def __init__(self, session: Session):
        self.session = session

    def insert(self, alert: NewAlert) -> Alert:
        row = AlertRow(
            location_id=alert.location_id,
            zone_id=alert.zone_id,
            device_id=alert.device_id,
            severity=alert.severity,
            message=alert.message,
            event_type=alert.event_type,
            status=alert.status,
        )
        self.session.add(row)
        self.session.commit()
        self.session.refresh(row)
        return _to_alert(row)

    def list(
        self,
        *,
        status: Optional[str] = "active",  # None means all statuses
        location_id: Optional[UUID] = None,
        zone_id: Optional[UUID] = None,
        since: Optional[datetime] = None,
        limit: int = 50,
    ) -> list[Alert]:
        query = select(AlertRow)
        if status is not None:
            query = query.where(AlertRow.status == status)
        if location_id is not None:
            query = query.where(AlertRow.location_id == location_id)
        if zone_id is not None:
            query = query.where(AlertRow.zone_id == zone_id)
        if since is not None:
            query = query.where(AlertRow.created_at >= since)
        query = query.order_by(AlertRow.created_at.desc(), AlertRow.id.desc()).limit(limit)
        return [_to_alert(row) for row in self.session.execute(query).scalars().all()]
