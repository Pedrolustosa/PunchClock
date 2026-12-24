from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status

from punch_clock.core.dependencies import (
    CreateHolidayHandlerDep,
    DeleteHolidayHandlerDep,
    ImportNationalHolidaysHandlerDep,
    ListHolidaysHandlerDep,
)
from punch_clock.core.security import CurrentUserDep, get_current_user, require_roles
from punch_clock.modules.holidays.application.commands.create_holiday_command import (
    CreateHolidayCommand,
)
from punch_clock.modules.holidays.application.commands.delete_holiday_command import (
    DeleteHolidayCommand,
)
from punch_clock.modules.holidays.application.commands.import_national_holidays_command import (
    ImportNationalHolidaysCommand,
)
from punch_clock.modules.holidays.application.dtos.holiday_dto import HolidayDto
from punch_clock.modules.holidays.application.dtos.import_result_dto import ImportResultDto
from punch_clock.modules.holidays.application.queries.list_holidays_query import (
    ListHolidaysQuery,
)
from punch_clock.modules.holidays.application.requests.create_holiday_request import (
    CreateHolidayRequest,
)
from punch_clock.modules.holidays.application.requests.import_national_request import (
    ImportNationalHolidaysRequest,
)
from punch_clock.modules.holidays.application.requests.list_holidays_params import (
    ListHolidaysParams,
)
from punch_clock.modules.holidays.application.responses.holidays_response import (
    HolidaysResponse,
)
from punch_clock.modules.users.domain.user_role import UserRole

router = APIRouter(prefix="/api/holidays", tags=["Holidays"])
admin_only = [Depends(require_roles(UserRole.ADMIN))]
authenticated = [Depends(get_current_user)]


@router.get("", dependencies=authenticated)
async def list_holidays(
    params: Annotated[ListHolidaysParams, Query()],
    handler: ListHolidaysHandlerDep,
) -> HolidaysResponse:
    return await handler.handle(ListHolidaysQuery(year=params.year))


@router.post("/import-national", dependencies=admin_only)
async def import_national_holidays(
    request: ImportNationalHolidaysRequest,
    current_user: CurrentUserDep,
    handler: ImportNationalHolidaysHandlerDep,
) -> ImportResultDto:
    return await handler.handle(
        ImportNationalHolidaysCommand(year=request.year, actor_id=current_user.user_id)
    )


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=admin_only)
async def create_holiday(
    request: CreateHolidayRequest,
    current_user: CurrentUserDep,
    handler: CreateHolidayHandlerDep,
) -> HolidayDto:
    return await handler.handle(
        CreateHolidayCommand(
            day=request.date,
            name=request.name,
            kind=request.kind,
            actor_id=current_user.user_id,
        )
    )


@router.delete("/{holiday_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=admin_only)
async def delete_holiday(
    holiday_id: UUID, current_user: CurrentUserDep, handler: DeleteHolidayHandlerDep
) -> Response:
    await handler.handle(DeleteHolidayCommand(holiday_id=holiday_id, actor_id=current_user.user_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
