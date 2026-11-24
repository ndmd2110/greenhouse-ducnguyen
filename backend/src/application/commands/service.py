from __future__ import annotations

from typing import Any, Optional
from uuid import UUID

from src.application.actuators.transition_service import ActuatorTransitionService
from src.application.commands.dto import CommandLogDto, entry_to_dto
from src.domain.actuators.errors import PolicyViolationError
from src.domain.actuators.ports import ActuatorPort
from src.domain.commands.base import STATUS_FAILED, STATUS_REJECTED, STATUS_SUCCESS
from src.domain.commands.invoker import CommandInvoker, command_for
from src.domain.events.bus import EventBus
from src.domain.events.events import CommandFailed
from src.domain.sensors.errors import DeviceNotFoundError
from src.infrastructure.persistence.actuator_state_repository import ActuatorStateRepository
from src.infrastructure.persistence.command_log_repository import CommandLogRepository
from src.infrastructure.persistence.device_repository import DeviceRepository


class CommandService:
    """guard -> decorated port -> state update -> command_log (+ CommandFailed on failure).

    Raises DeviceNotFoundError (404) and CommandError (400, no log row).
    Returns the log row for success / failed / rejected; the router maps rejected to 409.
    """

    def __init__(
        self,
        devices: DeviceRepository,
        states: ActuatorStateRepository,
        log: CommandLogRepository,
        port: ActuatorPort,
        bus: Optional[EventBus] = None,
        invoker: Optional[CommandInvoker] = None,
    ) -> None:
        self._devices = devices
        self._states = states
        self._log = log
        self._port = port
        self._bus = bus or EventBus()
        self._invoker = invoker or CommandInvoker()
        self._transitions = ActuatorTransitionService(states, self._bus)

    def submit(self, command_type: str, device_id: UUID, payload: Optional[dict[str, Any]] = None) -> CommandLogDto:
        # 1. Device must exist and be an actuator.
        device = self._devices.get_device(device_id)
        if device is None or device.role != "actuator":
            raise DeviceNotFoundError(f"Actuator '{device_id}' was not found.")

        # 2. Unknown type / bad payload -> CommandError, no log row.
        command = command_for(command_type, device_id, payload)

        # 3. Guard: not allowed in the saved state -> rejected. No apply, no state write.
        context = self._states.get_or_create(device_id)
        allowed = context.allowed_commands(device.device_type)
        if command.command_type not in allowed:
            message = (
                f"'{command.command_type}' is not allowed while '{context.state}'. "
                f"Allowed: {', '.join(allowed) or 'none'}."
            )
            return self._write(command.command_type, device_id, command.payload, STATUS_REJECTED, message)

        # 4. Execute through the decorated port. A policy block -> failed, state untouched.
        try:
            self._invoker.run(command, self._port)
        except PolicyViolationError as exc:
            return self._fail(device, command.command_type, command.payload, exc.message)
        except Exception as exc:  # adapter error: still audited, still a failure
            return self._fail(device, command.command_type, command.payload, str(exc))

        # 5. Save state only when the target differs (light level change on a running light keeps state).
        target = command.target_state
        if target is not None and target != context.state:
            self._transitions.transition(device, context, target)  # publishes ActuatorStateChanged
        return self._write(command.command_type, device_id, command.payload, STATUS_SUCCESS, None)

    def list_recent(self, limit: int = 50) -> list[CommandLogDto]:
        return [entry_to_dto(e) for e in self._log.list_recent(limit)]

    def _fail(self, device, command_type: str, payload: dict, message: str) -> CommandLogDto:
        dto = self._write(command_type, device.id, payload, STATUS_FAILED, message)
        self._bus.publish(
            CommandFailed(
                device_id=device.id,
                location_id=device.location_id,
                zone_id=device.zone_id,
                command_type=command_type,
                message=message,
            )
        )
        return dto

    def _write(self, command_type: str, device_id: UUID, payload: dict, status: str, message: Optional[str]) -> CommandLogDto:
        entry = self._log.add(
            device_id=device_id,
            command_type=command_type,
            payload=payload,
            status=status,
            error_message=message,
        )
        return entry_to_dto(entry)
