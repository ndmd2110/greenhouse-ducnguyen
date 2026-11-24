"""Composition root for Phase 11: one EventBus per unit of work (request or sampler tick).

Builds the bus, subscribes both handlers, and is the only place that hands an AlertRepository
to anything. Publishers (ReadingIngest, CommandService, ActuatorTransitionService) receive the bus.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from src.application.alerts.subscribers import AlertPersistenceSubscriber, MoistureThresholdSubscriber
from src.domain.events.bus import EventBus
from src.infrastructure.persistence.alert_repository import AlertRepository
from src.infrastructure.persistence.location_repository import LocationRepository


def build_event_bus(session: Session) -> EventBus:
    bus = EventBus()
    MoistureThresholdSubscriber(bus, LocationRepository(session)).register()
    AlertPersistenceSubscriber(AlertRepository(session)).register(bus)
    # Optional MetricsSubscriber would subscribe here. Phase 12 adds the WebSocket relay here.
    return bus
