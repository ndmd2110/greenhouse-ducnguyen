from __future__ import annotations

from typing import Any, Optional
from uuid import UUID

from src.domain.actuators.ports import ActuatorPort
from src.domain.commands.base import Command, UnknownCommandError
from src.domain.commands.light import SetLightLevelCommand
from src.domain.commands.pump import StartPumpCommand, StopPumpCommand

# Registry: type string -> class. Adding a command = one new class + one line here.
COMMAND_REGISTRY: dict[str, type[Command]] = {
    cls.command_type: cls for cls in (StartPumpCommand, StopPumpCommand, SetLightLevelCommand)
}


def command_for(command_type: str, device_id: UUID, payload: Optional[dict[str, Any]] = None) -> Command:
    cls = COMMAND_REGISTRY.get(command_type)
    if cls is None:
        known = ", ".join(sorted(COMMAND_REGISTRY))
        raise UnknownCommandError(f"Unknown command_type '{command_type}'. Known: {known}.")
    return cls(device_id, payload)


class CommandInvoker:
    """Runs any Command against a port. Never branches on command_type."""

    def run(self, command: Command, port: ActuatorPort) -> None:
        command.execute(port)
