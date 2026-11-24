from __future__ import annotations

from typing import Optional

from src.domain.actuators.context import ActuatorContext
from src.domain.devices.entity import Device
from src.domain.events.bus import EventBus
from src.domain.events.events import ActuatorStateChanged
from src.infrastructure.persistence.actuator_state_repository import ActuatorStateRepository


class ActuatorTransitionService:
    """The one place that saves an actuator state change, then publishes ActuatorStateChanged.

    Used by the transition endpoint (via ActuatorStateService) and by CommandService.
    Publishes only; it never touches alerts.
    """

    def __init__(self, states: ActuatorStateRepository, bus: Optional[EventBus] = None) -> None:
        self._states = states
        self._bus = bus or EventBus()

    def transition(self, device: Device, context: ActuatorContext, target: str) -> ActuatorContext:
        previous = context.state
        context.transition(target)  # raises before anything is saved when the edge is illegal
        self._states.save(context)
        self._bus.publish(
            ActuatorStateChanged(
                device_id=device.id,
                location_id=device.location_id,
                zone_id=device.zone_id,
                previous_state=previous,
                state=context.state,
            )
        )
        return context
