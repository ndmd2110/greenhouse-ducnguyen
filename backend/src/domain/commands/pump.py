from __future__ import annotations

from src.domain.actuators.ports import ActuatorPort
from src.domain.actuators.state import IDLE, RUNNING
from src.domain.commands.base import Command


class StartPumpCommand(Command):
    command_type = "start_pump"
    target_state = RUNNING

    def execute(self, port: ActuatorPort) -> None:
        port.apply(self.device_id, self.command_type, self.payload)


class StopPumpCommand(Command):
    command_type = "stop_pump"
    target_state = IDLE

    def execute(self, port: ActuatorPort) -> None:
        port.apply(self.device_id, self.command_type, self.payload)
