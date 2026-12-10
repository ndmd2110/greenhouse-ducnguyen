# PatternLab Smart Greenhouse

Phased course project (Design Patterns and OOP Techniques, Xamk 2026). A FastAPI backend
(layered: domain / application / infrastructure / interfaces), PostgreSQL with Alembic
migrations, and a React + Tailwind dashboard. Phases 1–12 (the required track) are done.

| Phase | Pattern / focus | Where |
|---:|---|---|
| 1 | Skeleton | three-tier app, Postgres, Scalar |
| 2 | Factory Method | `domain/sensors/creators.py` |
| 3 | Abstract Factory | `domain/devices/family_factory.py` |
| 4 | Builder | `domain/locations/config_builder.py` |
| 5 | Adapter | `infrastructure/adapters/sensors/` |
| 6 | Strategy | `domain/automation/strategy.py` |
| 7 | Facade | `application/overview/facade.py` |
| 8 | State | `domain/actuators/state.py` |
| 9 | Decorator | `infrastructure/adapters/actuators/*_decorator.py` |
| 10 | Command | `domain/commands/` |
| 11 | Observer | `domain/events/bus.py`, `application/alerts/subscribers.py` |
| 12 | API + WebSocket hardening | `interfaces/api/ws.py`, `application/realtime/`, `infrastructure/mqtt/` |

Answers to the phase questions: [`docs/questions/`](docs/questions/README.md).
Pattern notes: [`docs/patterns/`](docs/patterns/).

## Run it (no hardware, no broker)

```bash
cp .env.example .env            # first time only
docker compose up --build -d    # postgres + backend + frontend
```

The backend container runs `alembic upgrade head` before it starts, so an empty database is
migrated all the way through the Phase 12 `schema_hardening` revision, including the demo seed.

- Dashboard: http://localhost:5173
- REST + Scalar docs: http://localhost:8000/scalar (OpenAPI at `/openapi.json`)
- Health: http://localhost:8000/health

**What you should see:** the seeded *Demo moisture sensor (live)* is a simulation sensor with a
5-second interval and tracking on. Its value on the sensor card (and in the Overview zone card for
*Demo greenhouse / Demo bed*) changes by itself about every 5 seconds — no "Read now", no refresh.
The header badge shows **Live: connected**. Stop the backend (`docker compose stop backend`) and it
turns to **down (polling)**; start it again and it reconnects on its own.

Simulation alone is enough for the course demo. The ESP32 (device HTTP) and Mosquitto (MQTT) paths
below are optional.

## API surface

All REST lives under `/api` (no `/dev` routes). The React client uses one base URL
(`VITE_API_BASE_URL`, default `http://localhost:8000`) in `frontend/src/services/api.ts`.

| Capability | Routes |
|---|---|
| Sensors | `GET/POST /api/sensors`, `POST /api/sensors/{id}/read`, `GET /api/sensors/{id}/readings` |
| Devices | `GET /api/devices`, `POST /api/devices/provision`, `POST /api/devices/{id}/transition` |
| Sampling | `GET /api/devices/{id}/sampling`, `PATCH /api/devices/{id}/sampling` |
| Device HTTP | `POST /api/devices/{id}/readings` |
| Locations / config | `GET/POST /api/locations`, `GET /api/locations/{id}/config`, zones, device zone assignment |
| Automation | `GET/PUT /api/locations/{id}/automation`, `POST /api/locations/{id}/automation/evaluate` |
| Overview | `GET /api/locations/{id}/overview` |
| Actuators | `POST /api/actuators/{id}/apply`, `GET /api/actuators/executions` |
| Commands | `POST /api/commands`, `GET /api/commands` |
| Alerts | `GET /api/alerts` |

## Dashboard WebSocket — `WS /api/ws`

`ws://localhost:8000/api/ws` (derived from `VITE_API_BASE_URL`, `http` → `ws`, `https` → `wss`).
This socket is for the dashboard only; devices never connect to it.

It is one more **Observer subscriber** (`DashboardSubscriber`) on the same EventBus as Phase 11.
It only forwards events; it does not insert alerts or run strategies/commands. Every message is
`{ "type": ..., "payload": {...} }`:

| `type` | payload |
|---|---|
| `reading.created` | `device_id`, `value`, `unit`, `source`, `recorded_at`, `location_id`, `zone_id` (when assigned) |
| `actuator.state_changed` | `device_id`, `previous_state`, `state`, `location_id`, `zone_id` |
| `alert.created` | `id`, `severity`, `message`, `event_type`, `device_id`, `location_id`, `created_at`, `zone_id` (when assigned) |

`reading.created` is only published by `ReadingIngest`, and only when the device has tracking on.
Tracking off still stores the row, but no frame is sent.

**Polling fallback:** `frontend/src/services/realtime.ts` reconnects with backoff. While the socket
is connected, sensor cards stop the Phase 5 readings poll and the event feed stops the Phase 11
alerts poll. While it is down, both polls run again every 5 seconds.

## Device HTTP (optional, for an ESP32 with `protocol: http`)

The controller reads its settings, then posts readings on its own clock. The backend never polls it
and never pushes config to it.

```bash
DEVICE=<sensor id with default_config.protocol = "http">
curl http://localhost:8000/api/devices/$DEVICE/sampling
# {"device_id":"...","sampling_interval_seconds":5,"tracking_enabled":true}

curl -X POST http://localhost:8000/api/devices/$DEVICE/readings \
     -H "Content-Type: application/json" -d '{"value": 0.41, "unit": "vwc"}'
```

The route runs the Phase 5 translator with `source: "http"`, then `ReadingIngest`. A row appears in
`sensor_readings`, and with tracking on the dashboard gets a `reading.created` frame. Unknown device
→ logged and dropped (404).

## MQTT (optional)

Mosquitto is a Compose **profile**, so a normal `docker compose up` does not start it, and the
backend only starts its subscriber when `MQTT_BROKER_URL` is set.

```bash
# .env
MQTT_BROKER_URL=mqtt://mosquitto:1883

docker compose --profile mqtt up --build -d
```

| Topic | Direction | Body |
|---|---|---|
| `greenhouse/devices/{device_id}/reading` | device → backend | `{"value": 0.41, "unit": "vwc"}` |
| `greenhouse/devices/{device_id}/config` | backend → device (retained) | `{"sampling_interval_seconds": 30, "tracking_enabled": true}` |

Smoke test (device must have `default_config.protocol = "mqtt"`):

```bash
docker exec mosquitto mosquitto_pub -t "greenhouse/devices/$DEVICE/reading" -m '{"value": 0.38, "unit": "vwc"}'
```

The subscriber runs the same translator with `source: "mqtt"`, then `ReadingIngest`. Saving the
sampling settings of an `mqtt` device publishes the retained config message, which the controller
should follow.

## Schema notes (migration chain)

| Revision | Adds |
|---|---|
| `e5b18f32b230` | baseline |
| `f9224dba48fe` | `devices` |
| `3c3a1f4d7edf` | `locations`, `zones`, device `zone_id` / `location_id` |
| `a7d3c9e15b42` | `sensor_readings` + index `(device_id, recorded_at DESC)` |
| `b4e8d2a61c07` | `automation_rules` |
| `c1a9f0e27d35` | `actuator_states` |
| `d2b7a4c93e18` | `actuator_execution_log` |
| `e6f1c8a24d90` | `command_log` |
| `f7a2d9b35e11` | `alerts` |
| `a9c3e7d41f02` | **Phase 12 `schema_hardening`**: indexes `alerts (status, created_at)`, `alerts (location_id, created_at)`, `actuator_execution_log (created_at)`; documents FK `ON DELETE` rules; idempotent demo seed |

`ON DELETE`: zones and automation rules cascade with their location; readings, actuator state and
both logs cascade with their device; a device's zone/location and an alert's
location/zone/device become `NULL` so history survives.

## Tests

```bash
docker compose exec backend pytest
```
