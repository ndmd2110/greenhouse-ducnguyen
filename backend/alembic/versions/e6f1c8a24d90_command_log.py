"""command_log: one row per command attempt (success / failed / rejected)

Revision ID: e6f1c8a24d90
Revises: d2b7a4c93e18
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "e6f1c8a24d90"
down_revision: Union[str, Sequence[str], None] = "d2b7a4c93e18"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "command_log",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("command_type", sa.String(length=64), nullable=False),
        sa.Column("device_id", sa.UUID(), nullable=False),
        sa.Column("payload", sa.JSON().with_variant(JSONB(), "postgresql"), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_command_log_device_id"), "command_log", ["device_id"], unique=False)
    op.create_index(op.f("ix_command_log_created_at"), "command_log", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_command_log_created_at"), table_name="command_log")
    op.drop_index(op.f("ix_command_log_device_id"), table_name="command_log")
    op.drop_table("command_log")
