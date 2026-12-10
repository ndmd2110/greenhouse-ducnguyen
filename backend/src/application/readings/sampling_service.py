"""Phase 12: sampling settings for one device.

- `get` is what an ESP32 with `protocol=http` calls before it starts posting readings.
- `update` stores the two columns. For `protocol=mqtt`, and only when a broker is configured,
  it also asks the config publisher to send a retained `{interval, tracking}` message.
  `http` devices just read the columns with GET; the backend never pushes to them or polls them.
"""
from __future__ import annotations

from typing import Callable, Optional
from uuid import UUID

from src.application.readings.dto import SamplingDto
from src.domain.devices.entity import Device
from src.domain.sensors.errors import DeviceNotFoundError
from src.domain.sensors.protocols import PROTOCOL_MQTT, resolve_protocol
from src.domain.sensors.sampling import validate_sampling_interval
from src.infrastructure.persistence.device_repository import DeviceRepository

# (device_id, sampling_interval_seconds, tracking_enabled) -> None
ConfigPublisher = Callable[[UUID, int, bool], None]


def _to_dto(device: Device) -> SamplingDto:
    return SamplingDto(
        device_id=device.id,
        sampling_interval_seconds=device.sampling_interval_seconds,
        tracking_enabled=device.tracking_enabled,
    )


class SamplingService:
    def __init__(self, devices: DeviceRepository, publish_config: Optional[ConfigPublisher] = None) -> None:
        self._devices = devices
        self._publish_config = publish_config  # None = no broker configured

    def get(self, device_id: UUID) -> SamplingDto:
        device = self._devices.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(f"Device '{device_id}' was not found.")
        return _to_dto(device)

    def update(self, device_id: UUID, interval_seconds: int, tracking_enabled: bool) -> SamplingDto:
        interval = validate_sampling_interval(interval_seconds)
        device = self._devices.update_sampling(device_id, interval, tracking_enabled)
        if self._publish_config is not None and resolve_protocol(device) == PROTOCOL_MQTT:
            self._publish_config(device.id, device.sampling_interval_seconds, device.tracking_enabled)
        return _to_dto(device)
