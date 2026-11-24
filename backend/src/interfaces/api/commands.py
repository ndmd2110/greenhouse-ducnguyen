from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from src.application.actuators.service import build_actuator_port
from src.application.commands.dto import CommandLogDto, CommandRequest
from src.application.commands.service import CommandService
from src.domain.commands.base import STATUS_REJECTED, CommandError
from src.domain.events.bus import EventBus
from src.domain.sensors.errors import DeviceNotFoundError
from src.infrastructure.persistence.actuator_state_repository import ActuatorStateRepository
from src.infrastructure.persistence.base import get_db
from src.infrastructure.persistence.command_log_repository import CommandLogRepository
from src.infrastructure.persistence.device_repository import DeviceRepository
from src.interfaces.api.dependencies import get_event_bus

router = APIRouter(prefix="/api/commands", tags=["commands"])


def get_command_service(db: Session = Depends(get_db), bus: EventBus = Depends(get_event_bus)) -> CommandService:
    return CommandService(
        DeviceRepository(db),
        ActuatorStateRepository(db),
        CommandLogRepository(db),
        build_actuator_port(db),
        bus,
    )


@router.post(
    "",
    response_model=CommandLogDto,
    responses={
        409: {"model": CommandLogDto, "description": "Rejected: not allowed in the current state (row still logged)."},
        404: {"description": "Device missing or not an actuator."},
        400: {"description": "Unknown command_type or invalid payload (no row logged)."},
    },
)
def submit_command(body: CommandRequest, service: CommandService = Depends(get_command_service)):
    """Run a command through the invoker and the decorated port.
    200 = success or failed (e.g. `Max run time exceeded`), 409 = rejected. Every attempt is in `command_log`."""
    try:
        result = service.submit(body.command_type, body.device_id, body.payload)
    except DeviceNotFoundError as err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(err))
    except CommandError as err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(err))
    if result.status == STATUS_REJECTED:
        return JSONResponse(status_code=status.HTTP_409_CONFLICT, content=jsonable_encoder(result))
    return result


@router.get("", response_model=List[CommandLogDto])
def list_commands(
    limit: int = Query(50, ge=1, le=200),
    service: CommandService = Depends(get_command_service),
):
    """Command history, newest first."""
    return service.list_recent(limit)
