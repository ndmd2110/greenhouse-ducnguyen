"""Phase 10 - Command pattern."""
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.domain.actuators.ports import ActuatorPort
from src.domain.commands.base import UnknownCommandError
from src.domain.commands.invoker import COMMAND_REGISTRY, CommandInvoker, command_for
from src.domain.commands.pump import StartPumpCommand
from src.infrastructure.persistence.base import Base, get_db
from src.infrastructure.persistence.models import ActuatorExecutionLogRow, ActuatorStateRow, CommandLogRow
from src.main import app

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


def pump_of(devices):
    return next(d for d in devices if d["device_type"] == "water_pump")


def light_of(devices):
    return next(d for d in devices if d["device_type"] == "grow_light")


def stored_state(session, device_id: str) -> ActuatorStateRow:
    session.expire_all()
    return session.get(ActuatorStateRow, UUID(device_id))


def count(session, model) -> int:
    session.expire_all()
    return session.execute(select(func.count()).select_from(model)).scalar_one()


def send(client, command_type, device_id, payload=None):
    body = {"command_type": command_type, "device_id": device_id}
    if payload is not None:
        body["payload"] = payload
    return client.post("/api/commands", json=body)


# ---------- unit: registry + invoker ----------


class SpyPort(ActuatorPort):
    def __init__(self):
        self.calls = []

    def apply(self, device_id, command, payload):
        self.calls.append((device_id, command, payload))


def test_registry_maps_type_to_class():
    assert set(COMMAND_REGISTRY) == {"start_pump", "stop_pump", "set_light_level"}
    assert isinstance(command_for("start_pump", uuid4(), {}), StartPumpCommand)


def test_unknown_type_raises():
    with pytest.raises(UnknownCommandError):
        command_for("launch_rocket", uuid4(), {})


def test_invoker_calls_execute_on_port():
    device_id = uuid4()
    port = SpyPort()
    CommandInvoker().run(command_for("set_light_level", device_id, {}), port)
    assert port.calls == [(device_id, "set_light_level", {"level": 1.0})]


# ---------- integration ----------


def test_illegal_command_rejected_logged(client, session):
    pump = pump_of(provision(client))
    before = stored_state(session, pump["id"])
    before_state, before_at = before.state, before.updated_at

    resp = send(client, "stop_pump", pump["id"])  # idle allows only start_pump

    assert resp.status_code == 409
    body = resp.json()
    assert body["status"] == "rejected"
    assert body["command_type"] == "stop_pump"
    row = stored_state(session, pump["id"])
    assert (row.state, row.updated_at) == (before_state, before_at)
    assert count(session, ActuatorExecutionLogRow) == 0  # no apply
    history = client.get("/api/commands").json()
    assert history[0]["id"] == body["id"] and history[0]["status"] == "rejected"


def test_start_pump_transitions_to_running(client, session):
    pump = pump_of(provision(client))

    resp = send(client, "start_pump", pump["id"])

    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "success"
    assert stored_state(session, pump["id"]).state == "running"
    assert count(session, CommandLogRow) == 1
    assert count(session, ActuatorExecutionLogRow) == 1  # went through the decorated port
    listed = client.get("/api/devices?role=actuator").json()
    assert next(d for d in listed if d["id"] == pump["id"])["allowed_commands"] == ["stop_pump"]


def test_max_run_time_failure_is_logged_and_state_unchanged(client, session):
    pump = pump_of(provision(client))
    assert send(client, "start_pump", pump["id"]).status_code == 200
    row = stored_state(session, pump["id"])
    row.updated_at = datetime.now(timezone.utc) - timedelta(minutes=31)
    session.commit()

    resp = send(client, "stop_pump", pump["id"])

    assert resp.status_code == 200
    assert resp.json()["status"] == "failed"
    assert resp.json()["error_message"] == "Max run time exceeded"
    assert stored_state(session, pump["id"]).state == "running"
    executions = client.get("/api/actuators/executions").json()
    assert executions[0]["success"] is False


def test_unknown_type_is_400_without_row(client, session):
    pump = pump_of(provision(client))
    assert send(client, "launch_rocket", pump["id"]).status_code == 400
    assert count(session, CommandLogRow) == 0


def test_missing_device_and_sensor_are_404(client):
    devices = provision(client)
    sensor = next(d for d in devices if d["role"] == "sensor")
    assert send(client, "start_pump", str(uuid4())).status_code == 404
    assert send(client, "start_pump", sensor["id"]).status_code == 404


def test_set_light_level_on_running_light_does_not_transition(client, session):
    light = light_of(provision(client))
    assert light["allowed_commands"] == ["set_light_level"]

    assert send(client, "set_light_level", light["id"], {"level": 1}).status_code == 200
    first = stored_state(session, light["id"])
    assert first.state == "running"
    stamp = first.updated_at

    resp = send(client, "set_light_level", light["id"], {"level": 0.5})
    assert resp.status_code == 200 and resp.json()["status"] == "success"
    again = stored_state(session, light["id"])
    assert (again.state, again.updated_at) == ("running", stamp)


def test_pump_rejects_light_command(client):
    pump = pump_of(provision(client))
    assert send(client, "set_light_level", pump["id"]).status_code == 409


def test_history_newest_first(client):
    pump = pump_of(provision(client))
    send(client, "start_pump", pump["id"])
    send(client, "stop_pump", pump["id"])
    rows = client.get("/api/commands?limit=50").json()
    assert [r["command_type"] for r in rows[:2]] == ["stop_pump", "start_pump"]
    assert client.get("/api/commands?limit=0").status_code == 422
