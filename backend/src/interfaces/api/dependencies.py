from __future__ import annotations

from fastapi import Depends
from sqlalchemy.orm import Session

from src.domain.events.bus import EventBus
from src.infrastructure.event_wiring import build_event_bus
from src.infrastructure.persistence.base import get_db


def get_event_bus(db: Session = Depends(get_db)) -> EventBus:
    """One bus per request. FastAPI caches get_db per request, so subscribers share the request session."""
    return build_event_bus(db)
