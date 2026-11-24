from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Any, ClassVar, Optional
from uuid import UUID

from src.domain.actuators.ports import ActuatorPort

STATUS_SUCCESS = "success"
STATUS_FAILED = "failed"
STATUS_REJECTED = "rejected"


class CommandError(ValueError):
    """Bad command request (unknown type or invalid payload). API maps this to 400, no log row."""


class UnknownCommandError(CommandError):
    pass


class InvalidCommandPayloadError(CommandError):
    pass


class Command(ABC):
    """One actuator request as an object. Subclasses set command_type and target_state."""

    command_type: ClassVar[str]
    target_state: ClassVar[Optional[str]] = None  # state to save after a completed apply

    def __init__(self, device_id: UUID, payload: Optional[dict[str, Any]] = None) -> None:
        self.device_id = device_id
        self.payload: dict[str, Any] = dict(payload or {})

    @abstractmethod
    def execute(self, port: ActuatorPort) -> None:
        ...


@dataclass(frozen=True)
class CommandLogEntry:
    """One persisted command_log row."""

    id: UUID
    command_type: str
    device_id: UUID
    payload: dict[str, Any]
    status: str  # success | failed | rejected
    error_message: Optional[str]
    created_at: datetime
