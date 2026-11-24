from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.domain.commands.base import CommandLogEntry
from src.infrastructure.persistence.models import CommandLogRow


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def _to_entry(row: CommandLogRow) -> CommandLogEntry:
    return CommandLogEntry(
        id=row.id,
        command_type=row.command_type,
        device_id=row.device_id,
        payload=dict(row.payload or {}),
        status=row.status,
        error_message=row.error_message,
        created_at=_aware(row.created_at),
    )


class CommandLogRepository:
    def __init__(self, session: Session):
        self.session = session

    def add(
        self,
        *,
        device_id: UUID,
        command_type: str,
        payload: dict[str, Any],
        status: str,
        error_message: Optional[str] = None,
    ) -> CommandLogEntry:
        row = CommandLogRow(
            device_id=device_id,
            command_type=command_type,
            payload=dict(payload),
            status=status,
            error_message=error_message,
        )
        self.session.add(row)
        self.session.commit()
        self.session.refresh(row)
        return _to_entry(row)

    def list_recent(self, limit: int = 50) -> list[CommandLogEntry]:
        rows = self.session.execute(
            select(CommandLogRow)
            .order_by(CommandLogRow.created_at.desc(), CommandLogRow.id.desc())
            .limit(limit)
        ).scalars().all()
        return [_to_entry(row) for row in rows]
