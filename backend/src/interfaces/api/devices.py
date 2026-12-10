from typing import List, Optional
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from src.infrastructure.persistence.base import get_db
from src.infrastructure.persistence.device_repository import DeviceRepository
from src.application.devices.dto import DeviceDto, TransitionRequest
from src.application.devices.family_service import DeviceFamilyService
from src.application.devices.state_service import ActuatorStateService
from src.domain.actuators.errors import IllegalTransitionError, UnknownStateError
from src.domain.devices.family_factory import SimulationFactory, EdgeFactory
from uuid import UUID
from src.domain.events.bus import EventBus
from src.interfaces.api.dependencies import get_event_bus
import logging

from pydantic import BaseModel

from src.application.readings.device_ingest import DeviceReadingIngest
from src.application.readings.dto import ReadingDto, SamplingDto, SamplingUpdateDto
from src.application.readings.sampling_service import SamplingService
from src.application.readings.service import ReadingIngest
from src.domain.sensors.errors import DeviceNotFoundError, InvalidSamplingError, SensorReadError
from src.domain.sensors.reading import SOURCE_HTTP
from src.infrastructure.adapters.sensors.selector import select_sensor_port
from src.infrastructure.mqtt.subscriber import get_config_publisher
from src.infrastructure.persistence.reading_repository import ReadingRepository

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/devices", tags=["devices"])


def get_device_service(db: Session = Depends(get_db)) -> DeviceFamilyService:
    """
    Dependency injection for the device family service.
    Registers the available factories (Simulation and Edge).
    """
    repo = DeviceRepository(db)
    service = DeviceFamilyService(repo)

    # Register concrete factories (Abstract Factory pattern)
    service.register_factory(SimulationFactory())
    service.register_factory(EdgeFactory())

    return service


def get_state_service(db: Session = Depends(get_db), bus: EventBus = Depends(get_event_bus)) -> ActuatorStateService:
    return ActuatorStateService.from_session(db, bus)


@router.get("", response_model=List[DeviceDto])
def list_devices(
    family: Optional[str] = Query(None, description="Filter by device family (e.g., simulation, edge)"),
    role: Optional[str] = Query(None, description="Filter by device role (e.g., sensor, actuator)"),
    service: DeviceFamilyService = Depends(get_device_service),
    states: ActuatorStateService = Depends(get_state_service),
):
    """
    List devices with optional filtering by family and role.
    Actuators include `state` and `allowed_commands`.
    """
    devices = service.list_devices(family=family, role=role)
    return states.to_dtos(devices)


@router.post("/provision", response_model=List[DeviceDto], status_code=201)
def provision_family(
    family: str = Query(..., description="The family key to provision (e.g., simulation, edge)"),
    service: DeviceFamilyService = Depends(get_device_service),
    states: ActuatorStateService = Depends(get_state_service),
):
    """
    Provision a coherent kit of sensors and actuators for a specific device family.
    """
    try:
        devices = service.provision_family(family)
        return states.to_dtos(devices)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{device_id}/transition", response_model=DeviceDto)
def transition_device(
    device_id: UUID,
    body: TransitionRequest,
    states: ActuatorStateService = Depends(get_state_service),
):
    """Demo endpoint: move an actuator to `target`. 404 missing actuator, 409 illegal edge, 400 unknown state."""
    try:
        return states.transition(device_id, body.target)
    except DeviceNotFoundError as err:
        raise HTTPException(status_code=404, detail=str(err))
    except IllegalTransitionError as err:
        raise HTTPException(status_code=409, detail=str(err))
    except UnknownStateError as err:
        raise HTTPException(status_code=400, detail=str(err))


class DeviceReadingBody(BaseModel):
    """What an ESP32-style controller POSTs. Translated by the Phase 5 translator, not parsed here."""
    value: float
    unit: str


def get_sampling_service(db: Session = Depends(get_db)) -> SamplingService:
    return SamplingService(DeviceRepository(db), get_config_publisher())


def get_device_reading_ingest(
    db: Session = Depends(get_db), bus: EventBus = Depends(get_event_bus)
) -> DeviceReadingIngest:
    devices = DeviceRepository(db)
    return DeviceReadingIngest(devices, ReadingIngest(devices, ReadingRepository(db), select_sensor_port, bus))


@router.get("/{device_id}/sampling", response_model=SamplingDto)
def get_sampling(device_id: UUID, service: SamplingService = Depends(get_sampling_service)):
    """Device HTTP (Phase 12): the controller reads its interval and tracking flag, then posts on its own clock."""
    try:
        return service.get(device_id)
    except DeviceNotFoundError as err:
        raise HTTPException(status_code=404, detail=str(err))


@router.patch("/{device_id}/sampling", response_model=SamplingDto)
def update_sampling(
    device_id: UUID,
    body: SamplingUpdateDto,
    service: SamplingService = Depends(get_sampling_service),
):
    """Set sampling_interval_seconds (min 5) and tracking_enabled.

    `protocol=mqtt` + broker configured: also publishes a retained config message.
    `protocol=http`: only the columns change; the device picks them up with GET.
    """
    try:
        return service.update(device_id, body.sampling_interval_seconds, body.tracking_enabled)
    except DeviceNotFoundError as err:
        raise HTTPException(status_code=404, detail=str(err))
    except InvalidSamplingError as err:
        raise HTTPException(status_code=400, detail=str(err))


@router.post("/{device_id}/readings", response_model=ReadingDto, status_code=201)
def post_device_reading(
    device_id: UUID,
    body: DeviceReadingBody,
    ingest: DeviceReadingIngest = Depends(get_device_reading_ingest),
):
    """Device HTTP (Phase 12): `{value, unit}` -> Phase 5 translator (source "http") -> ReadingIngest.

    The route never publishes `reading.created`; ingest does, and only when tracking is on.
    """
    try:
        return ingest.ingest_payload(device_id, body.model_dump(), SOURCE_HTTP)
    except DeviceNotFoundError as err:
        logger.warning("Device HTTP: unknown device %s, reading dropped", device_id)
        raise HTTPException(status_code=404, detail=str(err))
    except SensorReadError as err:
        raise HTTPException(status_code=400, detail=str(err))
