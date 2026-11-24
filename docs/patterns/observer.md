# Observer pattern in the greenhouse project

Things that happen (a reading is stored, a command fails, a state is saved) are published as domain events on an
in-process `EventBus`. Whoever cares subscribes. Publishers do not know who listens.

## Subject vs subscribers

| Role        | Where |
| ----------- | ----- |
| Subject     | `domain/events/bus.py` — `EventBus.subscribe(event_type, handler)` and `publish(event)` |
| Events      | `domain/events/events.py` — `ReadingCreated`, `ThresholdCrossed`, `CommandFailed`, `ActuatorStateChanged`, `AlertCreated` |
| Publishers  | `ReadingIngest` (after insert, only when `tracking_enabled`), `CommandService` (on `failed`), `ActuatorTransitionService` (after every state save) |
| Subscribers | `MoistureThresholdSubscriber`, `AlertPersistenceSubscriber` (`application/alerts/subscribers.py`) |
| Wiring      | `infrastructure/event_wiring.py` — `build_event_bus(session)`, the only place an `AlertRepository` is handed out |

Handlers for one event class run synchronously in subscription order. A failing handler is logged and does not undo
the publisher's committed work.

## Flow

    ReadingIngest --ReadingCreated--> MoistureThresholdSubscriber --ThresholdCrossed--> AlertPersistenceSubscriber
    CommandService --CommandFailed-------------------------------------------------> AlertPersistenceSubscriber
    ActuatorTransitionService --ActuatorStateChanged (only "error" inserts)---------> AlertPersistenceSubscriber
                                                                                      | inserts alerts row
                                                                                      +--AlertCreated--> (Phase 12)

| event_type          | severity  | message                    |
| ------------------- | --------- | -------------------------- |
| `threshold.crossed` | warning   | `Moisture below zone low`  |
| `command.failed`    | warning   | the failure text, e.g. `Max run time exceeded` |
| `state.changed`     | critical  | `Actuator entered error`   |

`location_id` and `zone_id` are copied from the device at publish time. An unassigned device gives null ids; no zone
is ever invented, and a reading without a zone never produces a threshold event.

## Why Observer here

Without it, `ReadingIngest` would import the alerts repository and know every rule. With the bus, the sampler,
`POST /read` and MQTT translation share one ingest path and one publish; new reactions (metrics, WebSocket) are new
subscribers, not edits to publishers. A test checks that the three publishers never import `AlertRepository`.

## vs Phase 12 WebSocket

Phase 11 is in-process only. The dashboard feed (`#events`) polls `GET /api/alerts` every 5 seconds; alerts are in the
database, so a refresh keeps them. `frontend/src/services/realtime.ts` is a no-op stub. In Phase 12 a WebSocket
relay subscribes to the same bus (for example to `AlertCreated`) and pushes events to browsers. The socket is just
another subscriber; it never becomes a second publisher, and transports keep calling ingest, which already publishes.

The bus is built per unit of work (one per request, one per sampler tick) so subscribers share that session.
