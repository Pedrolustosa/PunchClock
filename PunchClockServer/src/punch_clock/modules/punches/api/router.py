from fastapi import APIRouter, status

from punch_clock.core.dependencies import GetTodayPunchesHandlerDep, RegisterPunchHandlerDep
from punch_clock.core.security import CurrentUserDep
from punch_clock.modules.punches.application.commands.register_punch_command import (
    RegisterPunchCommand,
)
from punch_clock.modules.punches.application.dtos.punch_dto import PunchDto
from punch_clock.modules.punches.application.queries.get_today_punches_query import (
    GetTodayPunchesQuery,
)
from punch_clock.modules.punches.application.requests.register_punch_request import (
    RegisterPunchRequest,
)
from punch_clock.modules.punches.application.responses.today_punches_response import (
    TodayPunchesResponse,
)
from punch_clock.shared.geolocation import LocationInput

router = APIRouter(prefix="/api/punches", tags=["Punches"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def register_punch(
    request: RegisterPunchRequest,
    current_user: CurrentUserDep,
    handler: RegisterPunchHandlerDep,
) -> PunchDto:
    location = (
        LocationInput(
            latitude=request.location.latitude,
            longitude=request.location.longitude,
            accuracy_meters=request.location.accuracy_meters,
        )
        if request.location is not None
        else None
    )
    return await handler.handle(
        RegisterPunchCommand(user_id=current_user.user_id, type=request.type, location=location)
    )


@router.get("/today")
async def get_today_punches(
    current_user: CurrentUserDep,
    handler: GetTodayPunchesHandlerDep,
) -> TodayPunchesResponse:
    return await handler.handle(GetTodayPunchesQuery(user_id=current_user.user_id))
