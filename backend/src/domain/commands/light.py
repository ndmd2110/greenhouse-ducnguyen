from __future__ import annotations

from typing import Any, Optional
from uuid import UUID

from src.domain.actuators.ports import ActuatorPort
from src.domain.actuators.state import IDLE, RUNNING
from src.domain.commands.base import Command, InvalidCommandPayloadError

DEFAULT_LEVEL = 1.0


class SetLightLevelCommand(Command):
    """Level 0..1. Any level above 0 means the light is running; level 0 turns it off (idle)."""

    command_type = "set_light_level"

    def __init__(self, device_id: UUID, payload: Optional[dict[str, Any]] = None) -> None:
        super().__init__(device_id, payload)
        raw = self.payload.get("level", DEFAULT_LEVEL)
        if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not 0 <= raw <= 1:
            raise InvalidCommandPayloadError("set_light_level needs 'level' between 0 and 1.")
        self.level = float(raw)
        self.payload["level"] = self.level

    @property
    def target_state(self) -> str:  # type: ignore[override]
        return RUNNING if self.level > 0 else IDLE

    def execute(self, port: ActuatorPort) -> None:
        port.apply(self.device_id, self.command_type, self.payload)
