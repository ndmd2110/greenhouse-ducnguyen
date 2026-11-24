# Command pattern in the greenhouse project

Every actuator action is an object with one method, `execute(port)`. The router never touches the port.

## Pieces

| Role             | Where                                        |
| ---------------- | -------------------------------------------- |
| Command          | `domain/commands/base.py` (`Command`)        |
| Concrete command | `StartPumpCommand`, `StopPumpCommand` (`pump.py`), `SetLightLevelCommand` (`light.py`) |
| Registry         | `COMMAND_REGISTRY` + `command_for()` in `invoker.py` |
| Invoker          | `CommandInvoker.run(command, port)`          |
| Receiver         | the decorated `ActuatorPort` from `build_actuator_port` (Logging -> MaxRunTime -> Simulation) |
| Client           | `CommandService.submit` (application layer)  |
| Audit            | `command_log` table via `CommandLogRepository` |

## One POST, in order

1. Device missing or not an actuator -> 404.
2. `command_for(type)` looks the class up in the registry. Unknown type or bad payload -> 400, **no** log row.
3. Guard: if the type is not in `allowed_commands(device_type)` for the saved state, insert `rejected` and return
   409 with that row. No apply, no state write.
4. `invoker.run(command, port)`. If the MaxRunTime decorator raises, insert `failed` with
   `Max run time exceeded`. State is untouched and the decorator already wrote its execution-log row.
5. After a completed apply, transition only when `target_state` differs (start -> running, stop -> idle).
   `set_light_level` with level > 0 on a running light keeps `running`. Then insert `success`.

The invoker has no `if command_type == ...`. Adding a command is one class plus one registry entry.

## Object vs function

A plain function call (`port.apply("start_pump", ...)` in the router) works, but then each route repeats the guard,
the state update and the audit. As objects, commands share one execute path, carry their own `target_state`, and can
be logged, queued or replayed later because the request is data.

## vs calling the port from the router

Calling the port from the router would skip the state guard and the audit, and tie HTTP to the actuator. Here the
router only maps HTTP to `submit` and maps the result status to 200 / 409.

## State table note

Phase 10 added `set_light_level` to `idle` and `running`. `allowed_commands(device_type)` gives lights only light
commands and pumps only pump commands, so a pump still shows `["start_pump"]` when idle.
