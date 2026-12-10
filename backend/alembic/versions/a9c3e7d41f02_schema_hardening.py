"""schema_hardening: Phase 12 indexes, FK delete-policy check, idempotent demo seed

Revision ID: a9c3e7d41f02
Revises: f7a2d9b35e11

Forward-only. Earlier revisions are not edited.

Indexes added here (the ones live traffic and the dashboard lean on):
- alerts (status, created_at)       -> "active alerts, newest first" for the event feed
- alerts (location_id, created_at)  -> event feed filtered by location
- actuator_execution_log (created_at) -> execution log, newest first

Already present from earlier phases (kept, not recreated):
- sensor_readings (device_id, recorded_at DESC)  [a7d3c9e15b42] -> latest reading per device
- command_log (created_at), command_log (device_id) [e6f1c8a24d90]

ON DELETE behaviour (already defined by the earlier revisions, documented here):
- zones.location_id -> locations                      CASCADE
- devices.zone_id / devices.location_id               SET NULL (device survives, becomes unassigned)
- sensor_readings / actuator_states / actuator_execution_log / command_log .device_id -> devices  CASCADE
- automation_rules.location_id -> locations           CASCADE
- alerts.location_id / zone_id / device_id            SET NULL (alert history survives)

Seed (idempotent, fixed ids, inserted only when missing):
one demo location + zone, one simulation moisture sensor (5 s interval, tracking on,
assigned to the zone), one water pump (idle) and one starting reading.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "a9c3e7d41f02"
down_revision: Union[str, Sequence[str], None] = "f7a2d9b35e11"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DEMO_LOCATION_ID = uuid.UUID("00000000-0000-4000-8000-000000000001")
DEMO_ZONE_ID = uuid.UUID("00000000-0000-4000-8000-000000000002")
DEMO_SENSOR_ID = uuid.UUID("00000000-0000-4000-8000-000000000003")
DEMO_PUMP_ID = uuid.UUID("00000000-0000-4000-8000-000000000004")
DEMO_READING_ID = uuid.UUID("00000000-0000-4000-8000-000000000005")


def upgrade() -> None:
    op.create_index("ix_alerts_status_created_at", "alerts", ["status", "created_at"])
    op.create_index("ix_alerts_location_created_at", "alerts", ["location_id", "created_at"])
    op.create_index("ix_actuator_execution_log_created_at", "actuator_execution_log", ["created_at"])
    _seed_demo()


def downgrade() -> None:
    _unseed_demo()
    op.drop_index("ix_actuator_execution_log_created_at", table_name="actuator_execution_log")
    op.drop_index("ix_alerts_location_created_at", table_name="alerts")
    op.drop_index("ix_alerts_status_created_at", table_name="alerts")


def _tables(bind):
    json_type = JSONB() if bind.dialect.name == "postgresql" else sa.JSON()
    locations = sa.table(
        "locations", sa.column("id", sa.UUID()), sa.column("name", sa.String()),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    zones = sa.table(
        "zones", sa.column("id", sa.UUID()), sa.column("location_id", sa.UUID()),
        sa.column("name", sa.String()), sa.column("moisture_threshold_low", sa.Float()),
        sa.column("moisture_threshold_high", sa.Float()), sa.column("schedule", sa.JSON()),
    )
    devices = sa.table(
        "devices", sa.column("id", sa.UUID()), sa.column("device_type", sa.String()),
        sa.column("role", sa.String()), sa.column("display_name", sa.String()),
        sa.column("default_config", json_type), sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("device_family", sa.String()), sa.column("sampling_interval_seconds", sa.Integer()),
        sa.column("tracking_enabled", sa.Boolean()), sa.column("zone_id", sa.UUID()),
        sa.column("location_id", sa.UUID()),
    )
    readings = sa.table(
        "sensor_readings", sa.column("id", sa.UUID()), sa.column("device_id", sa.UUID()),
        sa.column("value", sa.Float()), sa.column("unit", sa.String()), sa.column("source", sa.String()),
        sa.column("recorded_at", sa.DateTime(timezone=True)),
    )
    states = sa.table(
        "actuator_states", sa.column("device_id", sa.UUID()), sa.column("state", sa.String()),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    return locations, zones, devices, readings, states


def _missing(bind, table, row_id, key: str = "id") -> bool:
    column = table.c[key]
    return bind.execute(sa.select(column).where(column == row_id)).first() is None


def _seed_demo() -> None:
    bind = op.get_bind()
    locations, zones, devices, readings, states = _tables(bind)
    now = datetime.now(timezone.utc)

    if _missing(bind, locations, DEMO_LOCATION_ID):
        bind.execute(sa.insert(locations).values(id=DEMO_LOCATION_ID, name="Demo greenhouse", created_at=now))
    if _missing(bind, zones, DEMO_ZONE_ID):
        bind.execute(
            sa.insert(zones).values(
                id=DEMO_ZONE_ID, location_id=DEMO_LOCATION_ID, name="Demo bed",
                moisture_threshold_low=0.3, moisture_threshold_high=0.5, schedule={},
            )
        )
    if _missing(bind, devices, DEMO_SENSOR_ID):
        bind.execute(
            sa.insert(devices).values(
                id=DEMO_SENSOR_ID, device_type="moisture_sensor", role="sensor",
                display_name="Demo moisture sensor (live)",
                default_config={"unit": "vwc", "protocol": "simulation"},
                created_at=now, device_family="simulation",
                sampling_interval_seconds=5, tracking_enabled=True,
                zone_id=DEMO_ZONE_ID, location_id=DEMO_LOCATION_ID,
            )
        )
    if _missing(bind, devices, DEMO_PUMP_ID):
        bind.execute(
            sa.insert(devices).values(
                id=DEMO_PUMP_ID, device_type="water_pump", role="actuator",
                display_name="Demo water pump", default_config={"protocol": "simulation"},
                created_at=now, device_family="simulation",
                sampling_interval_seconds=300, tracking_enabled=True,
                zone_id=DEMO_ZONE_ID, location_id=DEMO_LOCATION_ID,
            )
        )
    if _missing(bind, states, DEMO_PUMP_ID, key="device_id"):
        bind.execute(sa.insert(states).values(device_id=DEMO_PUMP_ID, state="idle", updated_at=now))
    if _missing(bind, readings, DEMO_READING_ID):
        bind.execute(
            sa.insert(readings).values(
                id=DEMO_READING_ID, device_id=DEMO_SENSOR_ID, value=0.42, unit="vwc",
                source="simulation", recorded_at=now,
            )
        )


def _unseed_demo() -> None:
    bind = op.get_bind()
    locations, zones, devices, readings, states = _tables(bind)
    # Readings and actuator state cascade with their device.
    bind.execute(sa.delete(devices).where(devices.c.id.in_([DEMO_SENSOR_ID, DEMO_PUMP_ID])))
    bind.execute(sa.delete(zones).where(zones.c.id == DEMO_ZONE_ID))
    bind.execute(sa.delete(locations).where(locations.c.id == DEMO_LOCATION_ID))
