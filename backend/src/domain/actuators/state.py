from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from src.domain.actuators.errors import UnknownStateError

OFF = "off"
IDLE = "idle"
RUNNING = "running"
ERROR = "error"
MAINTENANCE = "maintenance"

INITIAL_STATE = IDLE

# Phase 10: light commands only make sense for lights, pump commands only for pumps.
LIGHT_DEVICE_TYPES = frozenset({"grow_light"})
LIGHT_COMMANDS = frozenset({"set_light_level"})


@dataclass(frozen=True)
class StateSpec:
    """One state: where it may go next and which commands are legal while in it."""

    name: str
    next_states: frozenset[str]
    commands: tuple[str, ...]


# The transition table. Every edge not listed here is illegal.
# "* -> error" is encoded by listing ERROR in every state except error itself.
STATES: dict[str, StateSpec] = {
    OFF: StateSpec(OFF, frozenset({IDLE, ERROR}), ()),
    IDLE: StateSpec(IDLE, frozenset({RUNNING, OFF, MAINTENANCE, ERROR}), ("start_pump", "set_light_level")),
    RUNNING: StateSpec(RUNNING, frozenset({IDLE, ERROR}), ("stop_pump", "set_light_level")),
    ERROR: StateSpec(ERROR, frozenset({IDLE, MAINTENANCE}), ()),  # error -> idle is the "reset"
    MAINTENANCE: StateSpec(MAINTENANCE, frozenset({IDLE, ERROR}), ()),
}


def get_spec(state: str) -> StateSpec:
    spec = STATES.get(state)
    if spec is None:
        raise UnknownStateError(f"Unknown actuator state '{state}'. Known: {', '.join(STATES)}.")
    return spec


def commands_for(spec: StateSpec, device_type: Optional[str]) -> list[str]:
    """Commands legal in this state for this kind of device.

    Lights get the light commands, everything else (pumps, or no type given) gets the pump commands.
    """
    is_light = device_type in LIGHT_DEVICE_TYPES
    return [c for c in spec.commands if (c in LIGHT_COMMANDS) == is_light]
