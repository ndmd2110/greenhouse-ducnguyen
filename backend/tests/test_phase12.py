"""Phase 12 - production API, dashboard WebSocket, device HTTP, optional MQTT bridge."""
from datetime import datetime, timezone
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.application.readings.device_ingest import DeviceReadingIngest
from src.application.readings.sampling_service import SamplingService
from src.application.readings.service import ReadingIngest
from src.application.realtime.ws_subscriber import DashboardSubscriber
from src.domain.events.bus import EventBus
from src.domain.events.events import ActuatorStateChanged, AlertCreated, ReadingCreated
from src.infrastructure.adapters.sensors.mqtt import MqttSensorAdapter
from src.infrastructure.adapters.sensors.selector import select_sensor_port
from src.infrastructure.mqtt.subscriber import config_topic, parse_device_id, reading_topic
from src.infrastructure.persistence.base import Base, get_db
from src.infrastructure.persistence.device_repository import DeviceRepository
from src.infrastructure.persistence.models import DeviceRow, ReadingRow
from src.infrastructure.persistence.reading_repository import ReadingRepository
from src.main import app

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
NOW = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)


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


def _override_get_db():
    s = TestingSession()
    try:
        yield s
    finally:
        s.close()


@pytest.fixture
def client():
    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_get_db
    yield TestClient(app)
    if previous is None:
        app.dependency_overrides.pop(get_db, None)
    else:
        app.dependency_overrides[get_db] = previous


def _first_sensor_id(client) -> str:
    resp = client.post("/api/devices/provision?family=simulation")
    assert resp.status_code == 201, resp.text
    return next(d["id"] for d in resp.json() if d["role"] == "sensor")


def _set_protocol(device_id: str, protocol: str) -> None:
    with TestingSession() as s:
        row = s.get(DeviceRow, UUID(device_id))
        row.default_config = {**(row.default_config or {}), "protocol": protocol}
        s.commit()


class FakeHub:
    def __init__(self) -> None:
        self.messages: list[dict] = []

    def publish(self, message: dict) -> None:
        self.messages.append(message)


# --- Device HTTP -------------------------------------------------------------------------


def test_get_sampling_returns_stored_columns(client):
    sensor_id = _first_sensor_id(client)
    client.patch(f"/api/devices/{sensor_id}/sampling", json={"sampling_interval_seconds": 30, "tracking_enabled": True})
    resp = client.get(f"/api/devices/{sensor_id}/sampling")
    assert resp.status_code == 200
    assert resp.json() == {"device_id": sensor_id, "sampling_interval_seconds": 30, "tracking_enabled": True}


def test_get_sampling_unknown_device_is_404(client):
    assert client.get(f"/api/devices/{uuid4()}/sampling").status_code == 404


def test_post_reading_goes_through_translator_with_http_source(client):
    sensor_id = _first_sensor_id(client)
    _set_protocol(sensor_id, "http")
    resp = client.post(f"/api/devices/{sensor_id}/readings", json={"value": 0.41, "unit": "vwc"})
    assert resp.status_code == 201, resp.text
    assert resp.json()["source"] == "http"
    with TestingSession() as s:
        rows = s.scalars(select(ReadingRow).where(ReadingRow.device_id == UUID(sensor_id))).all()
    assert [(r.value, r.source) for r in rows] == [(0.41, "http")]


def test_post_reading_unknown_device_is_dropped_with_404(client):
    resp = client.post(f"/api/devices/{uuid4()}/readings", json={"value": 0.4, "unit": "vwc"})
    assert resp.status_code == 404


def test_post_reading_bad_payload_is_rejected_by_translator(client):
    sensor_id = _first_sensor_id(client)
    resp = client.post(f"/api/devices/{sensor_id}/readings", json={"value": 0.4, "unit": "  "})
    assert resp.status_code == 400


def test_sampler_still_skips_http_devices(session, client):
    from src.application.readings.sampler import SimulationSampler

    sensor_id = _first_sensor_id(client)
    _set_protocol(sensor_id, "http")
    devices, readings = DeviceRepository(session), ReadingRepository(session)
    ingest = ReadingIngest(devices, readings, select_sensor_port, EventBus())
    SimulationSampler(devices, readings, ingest, select_sensor_port).run_once(NOW)
    assert readings.list_for_device(UUID(sensor_id), 5) == []


def test_device_ingest_publishes_only_when_tracking_on(session, client):
    sensor_id = UUID(_first_sensor_id(client))
    devices, readings = DeviceRepository(session), ReadingRepository(session)
    bus, seen = EventBus(), []
    bus.subscribe(ReadingCreated, seen.append)
    service = DeviceReadingIngest(devices, ReadingIngest(devices, readings, select_sensor_port, bus))

    service.ingest_payload(sensor_id, {"value": 0.5, "unit": "vwc"}, "http")
    assert len(seen) == 1 and seen[0].source == "http"

    devices.update_sampling(sensor_id, 60, False)
    service.ingest_payload(sensor_id, {"value": 0.6, "unit": "vwc"}, "http")
    assert len(seen) == 1  # tracking off: row stored, nothing published
    assert len(readings.list_for_device(sensor_id, 10)) == 2


def test_translator_default_source_is_still_mqtt():
    from src.domain.devices.entity import Device

    device = Device(id=uuid4(), device_type="moisture_sensor", role="sensor", device_family="simulation",
                    display_name="t", default_config={"protocol": "mqtt"})
    reading = MqttSensorAdapter(clock=lambda: NOW).translate(device, {"value": 0.3, "unit": "vwc"})
    assert reading.source == "mqtt"


# --- Sampling PATCH + retained MQTT config ------------------------------------------------


def test_sampling_patch_publishes_retained_config_only_for_mqtt_with_broker(session, client):
    sensor_id = UUID(_first_sensor_id(client))
    published = []
    publisher = lambda device_id, interval, tracking: published.append((device_id, interval, tracking))  # noqa: E731

    SamplingService(DeviceRepository(session), publisher).update(sensor_id, 30, True)
    assert published == []  # simulation device: nothing to publish

    _set_protocol(str(sensor_id), "mqtt")
    session.expire_all()
    SamplingService(DeviceRepository(session), publisher).update(sensor_id, 30, True)
    assert published == [(sensor_id, 30, True)]

    SamplingService(DeviceRepository(session), None).update(sensor_id, 45, True)  # no broker
    assert len(published) == 1


def test_topics():
    device_id = uuid4()
    assert parse_device_id(reading_topic(device_id)) == device_id
    assert config_topic(device_id) == f"greenhouse/devices/{device_id}/config"
    assert parse_device_id("greenhouse/devices/not-a-uuid/reading") is None
    assert parse_device_id(f"greenhouse/devices/{device_id}/config") is None


# --- Dashboard WebSocket ----------------------------------------------------------------


def test_dashboard_subscriber_message_shapes():
    hub, bus = FakeHub(), EventBus()
    DashboardSubscriber(hub).register(bus)
    device, zone, alert_id = uuid4(), uuid4(), uuid4()

    bus.publish(ReadingCreated(device_id=device, value=0.42, unit="vwc", source="simulation", recorded_at=NOW, zone_id=zone))
    bus.publish(ActuatorStateChanged(device_id=device, location_id=None, zone_id=None, previous_state="idle", state="running"))
    bus.publish(AlertCreated(alert_id=alert_id, device_id=device, location_id=None, zone_id=zone, severity="warning",
                             message="Moisture below zone low", alert_event_type="threshold.crossed", created_at=NOW))

    types = [m["type"] for m in hub.messages]
    assert types == ["reading.created", "actuator.state_changed", "alert.created"]
    reading = hub.messages[0]["payload"]
    assert reading["device_id"] == str(device) and reading["zone_id"] == str(zone) and reading["value"] == 0.42
    assert hub.messages[2]["payload"]["id"] == str(alert_id)


def test_reading_without_zone_has_no_zone_id():
    hub, bus = FakeHub(), EventBus()
    DashboardSubscriber(hub).register(bus)
    bus.publish(ReadingCreated(device_id=uuid4(), value=1.0, unit="lux", source="simulation", recorded_at=NOW))
    assert "zone_id" not in hub.messages[0]["payload"]


def test_ws_receives_reading_created_frame(monkeypatch):
    monkeypatch.setenv("SAMPLER_ENABLED", "0")
    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as live:  # runs the lifespan, which binds the hub to the loop
            sensor_id = _first_sensor_id(live)
            with live.websocket_connect("/api/ws") as ws:
                assert ws.receive_json()["type"] == "hello"
                assert live.post(f"/api/sensors/{sensor_id}/read").status_code == 201
                frame = ws.receive_json()
                assert frame["type"] == "reading.created"
                assert frame["payload"]["device_id"] == sensor_id
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous
