"""Phase 11 - Observer (event bus + alert subscribers)."""
import inspect
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import src.application.actuators.transition_service as transition_module
import src.application.commands.service as command_module
import src.application.readings.service as ingest_module
from src.application.alerts.subscribers import AlertPersistenceSubscriber, MoistureThresholdSubscriber
from src.application.readings.sampler import SimulationSampler
from src.application.readings.service import ReadingIngest
from src.domain.events.bus import EventBus
from src.domain.events.events import (
    ActuatorStateChanged,
    AlertCreated,
    CommandFailed,
    ReadingCreated,
    ThresholdCrossed,
)
from src.domain.locations.entity import Zone
from src.domain.sensors.reading import Reading
from src.infrastructure.adapters.sensors.selector import select_sensor_port
from src.infrastructure.event_wiring import build_event_bus
from src.infrastructure.persistence.alert_repository import AlertRepository
from src.infrastructure.persistence.base import Base, get_db
from src.infrastructure.persistence.device_repository import DeviceRepository
from src.infrastructure.persistence.models import ActuatorStateRow, AlertRow, ReadingRow
from src.infrastructure.persistence.reading_repository import ReadingRepository
from src.main import app

NOW = datetime(2026, 11, 24, 12, 0, tzinfo=timezone.utc)

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)


@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture
def session():
    s = TestingSession()
    try:
        yield s
    finally:
        s.close()


@pytest.fixture
def client():
    def override_get_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    if previous is None:
        app.dependency_overrides.pop(get_db, None)
    else:
        app.dependency_overrides[get_db] = previous


def provision(client) -> list[dict]:
    resp = client.post("/api/devices/provision?family=simulation")
    assert resp.status_code == 201, resp.text
    return resp.json()


def by_type(devices, device_type):
    return next(d for d in devices if d["device_type"] == device_type)


def create_greenhouse(client) -> dict:
    resp = client.post(
        "/api/locations",
        json={
            "location_name": "Greenhouse A",
            "zones": [
                {"name": "Bench 1", "moisture_threshold_low": 0.20, "moisture_threshold_high": 0.60},
                {"name": "Bench 2", "moisture_threshold_low": 0.20, "moisture_threshold_high": 0.60},
            ],
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def zone_named(config, name):
    return next(z for z in config["zones"] if z["name"] == name)


def assign(client, device_id, zone_id):
    resp = client.patch(f"/api/devices/{device_id}/zone", json={"zone_id": zone_id})
    assert resp.status_code == 200, resp.text


def alert_rows(session) -> list[AlertRow]:
    session.expire_all()
    return session.execute(select(AlertRow)).scalars().all()


def spy(bus: EventBus, event_type: type) -> list:
    seen: list = []
    bus.subscribe(event_type, seen.append)
    return seen


def moisture_reading(device_id: str, value: float) -> Reading:
    return Reading(device_id=UUID(device_id), value=value, unit="vwc", source="simulation", recorded_at=NOW)


# ---------- unit: bus + subscribers with fakes ----------


def test_bus_runs_handlers_in_subscription_order():
    bus, calls = EventBus(), []
    bus.subscribe(ReadingCreated, lambda e: calls.append("first"))
    bus.subscribe(ReadingCreated, lambda e: calls.append("second"))
    bus.subscribe(CommandFailed, lambda e: calls.append("other"))
    bus.publish(ReadingCreated(uuid4(), 0.1, "vwc", "simulation", NOW))
    assert calls == ["first", "second"]


class FakeZones:
    def __init__(self, zone):
        self.zone = zone

    def get_zone(self, zone_id):
        return self.zone if self.zone and self.zone.id == zone_id else None


@pytest.mark.parametrize(
    "value,unit,has_zone,expected",
    [
        (0.10, "vwc", True, 1),
        (0.20, "vwc", True, 0),  # strictly below only
        (0.10, "lux", True, 0),
        (0.10, "vwc", False, 0),  # no zone -> no threshold event
    ],
)
def test_threshold_rule(value, unit, has_zone, expected):
    zone = Zone(name="Bench 1", moisture_threshold_low=0.20, moisture_threshold_high=0.6, id=uuid4(), location_id=uuid4())
    bus = EventBus()
    MoistureThresholdSubscriber(bus, FakeZones(zone)).register()
    crossed = spy(bus, ThresholdCrossed)
    bus.publish(
        ReadingCreated(
            uuid4(), value, unit, "simulation", NOW,
            location_id=zone.location_id if has_zone else None,
            zone_id=zone.id if has_zone else None,
        )
    )
    assert len(crossed) == expected


def test_subscriber_inserts_on_published_event(session):
    bus = EventBus()
    AlertPersistenceSubscriber(AlertRepository(session)).register(bus)
    created = spy(bus, AlertCreated)

    bus.publish(CommandFailed(None, None, None, "stop_pump", "Max run time exceeded"))
    bus.publish(ActuatorStateChanged(None, None, None, "idle", "running"))  # not error -> ignored

    rows = alert_rows(session)
    assert [(r.event_type, r.severity, r.message, r.status) for r in rows] == [
        ("command.failed", "warning", "Max run time exceeded", "active")
    ]
    assert len(created) == 1 and created[0].alert_id == rows[0].id


# ---------- ingest publishes reading.created ----------


def test_ingest_with_tracking_on_publishes(client, session):
    sensor = by_type(provision(client), "moisture_sensor")
    bus = EventBus()
    seen = spy(bus, ReadingCreated)
    ingest = ReadingIngest(DeviceRepository(session), ReadingRepository(session), select_sensor_port, bus)

    ingest.take_reading(UUID(sensor["id"]))  # same path as POST /read

    assert len(seen) == 1
    event = seen[0]
    assert event.device_id == UUID(sensor["id"]) and event.unit == "vwc" and event.source == "simulation"
    assert (event.location_id, event.zone_id) == (None, None)  # unassigned -> nulls


def test_sampler_publishes_through_same_ingest(client, session):
    provision(client)
    devices, readings = DeviceRepository(session), ReadingRepository(session)
    bus = EventBus()
    seen = spy(bus, ReadingCreated)
    ingest = ReadingIngest(devices, readings, select_sensor_port, bus)
    inserted = SimulationSampler(devices, readings, ingest, select_sensor_port).run_once(NOW)
    assert inserted >= 1 and len(seen) == inserted


def test_ingest_with_tracking_off_stores_but_does_not_publish(client, session):
    sensor = by_type(provision(client), "moisture_sensor")
    assert client.patch(
        f"/api/devices/{sensor['id']}/sampling",
        json={"sampling_interval_seconds": 300, "tracking_enabled": False},
    ).status_code == 200
    bus = EventBus()
    seen = spy(bus, ReadingCreated)
    ingest = ReadingIngest(DeviceRepository(session), ReadingRepository(session), select_sensor_port, bus)

    ingest.record(UUID(sensor["id"]), moisture_reading(sensor["id"], 0.10))

    session.expire_all()
    assert session.execute(select(func.count()).select_from(ReadingRow)).scalar_one() == 1
    assert seen == []


# ---------- the three alert rows ----------


def test_low_moisture_on_bench_1_creates_alert_and_filters_by_zone(client, session):
    config = create_greenhouse(client)
    bench1, bench2 = zone_named(config, "Bench 1"), zone_named(config, "Bench 2")
    sensor = by_type(provision(client), "moisture_sensor")
    assign(client, sensor["id"], bench1["id"])

    ingest = ReadingIngest(
        DeviceRepository(session), ReadingRepository(session), select_sensor_port, build_event_bus(session)
    )
    ingest.record(UUID(sensor["id"]), moisture_reading(sensor["id"], 0.10))

    rows = alert_rows(session)
    assert len(rows) == 1
    row = rows[0]
    assert (row.event_type, row.severity, row.message) == ("threshold.crossed", "warning", "Moisture below zone low")
    assert row.zone_id == UUID(bench1["id"])
    assert row.location_id == UUID(config["location"]["id"])

    listed = client.get(f"/api/alerts?zone_id={bench1['id']}").json()
    assert [a["id"] for a in listed] == [str(row.id)]
    assert set(listed[0]) == {
        "id", "location_id", "zone_id", "device_id", "severity", "message", "event_type", "status", "created_at"
    }
    assert client.get(f"/api/alerts?zone_id={bench2['id']}").json() == []
    assert len(client.get(f"/api/alerts?location_id={config['location']['id']}").json()) == 1


def test_reading_above_low_creates_no_alert(client, session):
    config = create_greenhouse(client)
    sensor = by_type(provision(client), "moisture_sensor")
    assign(client, sensor["id"], zone_named(config, "Bench 1")["id"])
    ingest = ReadingIngest(
        DeviceRepository(session), ReadingRepository(session), select_sensor_port, build_event_bus(session)
    )
    ingest.record(UUID(sensor["id"]), moisture_reading(sensor["id"], 0.35))
    assert alert_rows(session) == []


def test_failed_command_on_unassigned_pump_has_null_ids(client, session):
    pump = by_type(provision(client), "water_pump")
    assert client.post("/api/commands", json={"command_type": "start_pump", "device_id": pump["id"]}).status_code == 200
    session.expire_all()
    state = session.get(ActuatorStateRow, UUID(pump["id"]))
    state.updated_at = datetime.now(timezone.utc) - timedelta(minutes=31)
    session.commit()

    resp = client.post("/api/commands", json={"command_type": "stop_pump", "device_id": pump["id"]})
    assert resp.json()["status"] == "failed"

    rows = alert_rows(session)
    assert len(rows) == 1
    row = rows[0]
    assert (row.event_type, row.severity, row.message) == ("command.failed", "warning", "Max run time exceeded")
    assert (row.location_id, row.zone_id, row.device_id) == (None, None, UUID(pump["id"]))


def test_transition_to_error_creates_critical_alert(client, session):
    pump = by_type(provision(client), "water_pump")
    assert client.post(f"/api/devices/{pump['id']}/transition", json={"target": "running"}).status_code == 200
    assert alert_rows(session) == []  # state.changed only alerts for error

    assert client.post(f"/api/devices/{pump['id']}/transition", json={"target": "error"}).status_code == 200

    rows = alert_rows(session)
    assert [(r.event_type, r.severity, r.message) for r in rows] == [
        ("state.changed", "critical", "Actuator entered error")
    ]


# ---------- API ----------


def test_alerts_api_filters_and_validation(client, session):
    repo_bus = EventBus()
    AlertPersistenceSubscriber(AlertRepository(session)).register(repo_bus)
    repo_bus.publish(CommandFailed(None, None, None, "stop_pump", "first"))
    repo_bus.publish(CommandFailed(None, None, None, "stop_pump", "second"))

    listed = client.get("/api/alerts").json()
    assert [a["message"] for a in listed] == ["second", "first"]  # newest first
    assert len(client.get("/api/alerts?limit=1").json()) == 1
    assert client.get("/api/alerts?status=resolved").json() == []
    assert len(client.get("/api/alerts?status=all").json()) == 2
    assert client.get("/api/alerts?status=bogus").status_code == 400
    assert client.get("/api/alerts?limit=0").status_code == 422
    assert client.get("/api/alerts?limit=201").status_code == 422
    future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    assert client.get("/api/alerts", params={"since": future}).json() == []


def test_publishers_do_not_import_alert_repository():
    for module in (ingest_module, command_module, transition_module):
        source = inspect.getsource(module)
        assert "AlertRepository" not in source
        assert "alert_repository" not in source
        assert "AlertRow" not in source
