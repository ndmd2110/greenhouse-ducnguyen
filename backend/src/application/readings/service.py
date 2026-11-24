from typing import Callable, Optional
from uuid import UUID

from src.application.readings.dto import ReadingDto, reading_to_dto
from src.domain.devices.entity import Device
from src.domain.events.bus import EventBus
from src.domain.events.events import ReadingCreated
from src.domain.sensors.errors import DeviceNotFoundError, SensorReadError
from src.domain.sensors.ports import SensorPort
from src.domain.sensors.reading import Reading
from src.infrastructure.persistence.device_repository import DeviceRepository
from src.infrastructure.persistence.reading_repository import ReadingRepository

PortSelector = Callable[[Device], SensorPort]


class ReadingIngest:
    def __init__(
        self,
        devices: DeviceRepository,
        readings: ReadingRepository,
        select_port: PortSelector,
        bus: Optional[EventBus] = None,
    ) -> None:
        self._devices = devices
        self._readings = readings
        self._select_port = select_port
        self._bus = bus or EventBus()  # no bus given -> nothing listens (older tests)

    def _require_sensor(self, device_id: UUID) -> Device:
        device = self._devices.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(f"Device '{device_id}' was not found.")
        if device.role != "sensor":
            raise SensorReadError(f"Device '{device_id}' is not a sensor.")
        return device

    def take_reading(self, device_id: UUID) -> ReadingDto:
        """One-shot read: pick adapter -> port.read() -> persist -> DTO."""
        device = self._require_sensor(device_id)
        reading = self._select_port(device).read(device)
        return self._persist(device, reading)

    def record(self, device_id: UUID, reading: Reading) -> ReadingDto:
        """Persist an already translated reading (sampler now, MQTT in Phase 12)."""
        device = self._require_sensor(device_id)
        if reading.device_id != device_id:
            raise SensorReadError("Reading device_id does not match the target device.")
        return self._persist(device, reading)

    def list_readings(self, device_id: UUID, limit: int = 20) -> list[ReadingDto]:
        self._require_sensor(device_id)
        return [reading_to_dto(r) for r in self._readings.list_for_device(device_id, limit)]

    def _persist(self, device: Device, reading: Reading) -> ReadingDto:
        """The single ingest path for manual read, sampler and MQTT translation."""
        stored = self._readings.insert(reading)
        if device.tracking_enabled:  # tracking off: row is stored, nothing is published
            self._bus.publish(
                ReadingCreated(
                    device_id=stored.device_id,
                    value=stored.value,
                    unit=stored.unit,
                    source=stored.source,
                    recorded_at=stored.recorded_at,
                    location_id=device.location_id,  # None when unassigned
                    zone_id=device.zone_id,
                )
            )
        return reading_to_dto(stored)