from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from src.domain.commands.base import CommandLogEntry


class CommandRequest(BaseModel):
    """POST /api/commands body."""

    command_type: str
    device_id: UUID
    payload: Dict[str, Any] = Field(default_factory=dict)


class CommandLogDto(BaseModel):
    """One command_log row. Returned by POST (200 / 409) and listed by GET."""

    id: UUID
    command_type: str
    device_id: UUID
    payload: Dict[str, Any]
    status: Literal["success", "failed", "rejected"]
    error_message: Optional[str] = None
    created_at: datetime


def entry_to_dto(entry: CommandLogEntry) -> CommandLogDto:
    return CommandLogDto(
        id=entry.id,
        command_type=entry.command_type,
        device_id=entry.device_id,
        payload=entry.payload,
        status=entry.status,  # type: ignore[arg-type]
        error_message=entry.error_message,
        created_at=entry.created_at,
    )
