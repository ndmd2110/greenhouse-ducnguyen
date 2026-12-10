"""Phase 12: one path for readings that devices push to us (device HTTP and the MQTT broker).

Both callers hand over the raw payload dict. This service resolves the device, runs the
Phase 5 translator (with `source="http"` or `source="mqtt"`) and then calls ReadingIngest.
It never parses a second reading type and never publishes events itself: ReadingIngest
publishes `ReadingCreated`, and only when tracking is on.
"""
from __future__ import annotations

from typing import Any, Mapping
from uuid import UUID

from src.application.readings.dto import ReadingDto
from src.application.readings.service import ReadingIngest
from src.domain.sensors.errors import DeviceNotFoundError, SensorReadError
from src.infrastructure.adapters.sensors.mqtt import MqttSensorAdapter
from src.infrastructure.persistence.device_repository import DeviceRepository


class DeviceReadingIngest:
    def __init__(
        self,
        devices: DeviceRepository,
        ingest: ReadingIngest,
        translator: MqttSensorAdapter | None = None,
    ) -> None:
        self._devices = devices
        self._ingest = ingest
        self._translator = translator or MqttSensorAdapter()

    def ingest_payload(self, device_id: UUID, payload: Mapping[str, Any], source: str) -> ReadingDto:
        device = self._devices.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(f"Device '{device_id}' was not found.")
        if device.role != "sensor":
            raise SensorReadError(f"Device '{device_id}' is not a sensor.")
        reading = self._translator.translate(device, payload, source=source)
        return self._ingest.record(device_id, reading)
