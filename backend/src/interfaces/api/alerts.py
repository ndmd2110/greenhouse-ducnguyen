from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from src.application.alerts.dto import ALERT_STATUS_FILTERS, AlertDto, alert_to_dto
from src.infrastructure.persistence.alert_repository import AlertRepository
from src.infrastructure.persistence.base import get_db

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


@router.get("", response_model=List[AlertDto])
def list_alerts(
    status_filter: str = Query("active", alias="status", description="active | resolved | all"),
    location_id: Optional[UUID] = Query(None),
    zone_id: Optional[UUID] = Query(None),
    since: Optional[datetime] = Query(None, description="Only alerts with created_at at or after this time"),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Persisted alerts, newest `created_at` first. Read-only; alerts are written by subscribers."""
    if status_filter not in ALERT_STATUS_FILTERS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"status must be one of: {', '.join(ALERT_STATUS_FILTERS)}.",
        )
    if since is not None:  # compare in UTC (naive input is treated as UTC)
        since = since.replace(tzinfo=timezone.utc) if since.tzinfo is None else since.astimezone(timezone.utc)
    alerts = AlertRepository(db).list(
        status=None if status_filter == "all" else status_filter,
        location_id=location_id,
        zone_id=zone_id,
        since=since,
        limit=limit,
    )
    return [alert_to_dto(a) for a in alerts]
