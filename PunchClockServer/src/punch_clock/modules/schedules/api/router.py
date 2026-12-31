from uuid import UUID

from fastapi import APIRouter, Depends

from punch_clock.core.dependencies import (
    GetEmployeeScheduleHandlerDep,
    GetMyScheduleHandlerDep,
    GetScheduleHistoryHandlerDep,
    ListSchedulesHandlerDep,
    UpsertScheduleHandlerDep,
)
from punch_clock.core.security import CurrentUserDep, require_roles
from punch_clock.modules.schedules.application.commands.upsert_schedule_command import (
    UpsertScheduleCommand,
)
from punch_clock.modules.schedules.application.dtos.employee_schedule_dto import (
    EmployeeScheduleDto,
)
from punch_clock.modules.schedules.application.dtos.schedule_dto import ScheduleDto
from punch_clock.modules.schedules.application.queries.get_employee_schedule_query import (
    GetEmployeeScheduleQuery,
)
from punch_clock.modules.schedules.application.queries.get_my_schedule_query import (
    GetMyScheduleQuery,
)
from punch_clock.modules.schedules.application.queries.get_schedule_history_query import (
    GetScheduleHistoryQuery,
)
from punch_clock.modules.schedules.application.queries.list_schedules_query import (
    ListSchedulesQuery,
)
from punch_clock.modules.schedules.application.requests.upsert_schedule_request import (
    UpsertScheduleRequest,
)
from punch_clock.modules.schedules.application.responses.employee_schedules_response import (
    EmployeeSchedulesResponse,
)
from punch_clock.modules.schedules.application.responses.schedule_history_response import (
    ScheduleHistoryResponse,
)
from punch_clock.modules.schedules.application.responses.upsert_schedule_response import (
    UpsertScheduleResponse,
)
from punch_clock.modules.users.domain.user_role import COMPANY_ROLES

router = APIRouter(prefix="/api/schedules", tags=["Schedules"])


@router.get("/me")
async def get_my_schedule(
    current_user: CurrentUserDep,
    handler: GetMyScheduleHandlerDep,
) -> ScheduleDto:
    return await handler.handle(GetMyScheduleQuery(user_id=current_user.user_id))


@router.get("", dependencies=[Depends(require_roles(*COMPANY_ROLES))])
async def list_schedules(handler: ListSchedulesHandlerDep) -> EmployeeSchedulesResponse:
    return await handler.handle(ListSchedulesQuery())


@router.get("/{user_id}", dependencies=[Depends(require_roles(*COMPANY_ROLES))])
async def get_employee_schedule(
    user_id: UUID,
    handler: GetEmployeeScheduleHandlerDep,
) -> EmployeeScheduleDto:
    return await handler.handle(GetEmployeeScheduleQuery(user_id=user_id))


@router.get("/{user_id}/history", dependencies=[Depends(require_roles(*COMPANY_ROLES))])
async def get_schedule_history(
    user_id: UUID,
    handler: GetScheduleHistoryHandlerDep,
) -> ScheduleHistoryResponse:
    return await handler.handle(GetScheduleHistoryQuery(user_id=user_id))


@router.put("/{user_id}", dependencies=[Depends(require_roles(*COMPANY_ROLES))])
async def upsert_schedule(
    user_id: UUID,
    request: UpsertScheduleRequest,
    current_user: CurrentUserDep,
    handler: UpsertScheduleHandlerDep,
) -> UpsertScheduleResponse:
    return await handler.handle(
        UpsertScheduleCommand(
            user_id=user_id,
            start_time=request.start_time,
            end_time=request.end_time,
            lunch_minutes=request.lunch_minutes,
            tolerance_minutes=request.tolerance_minutes,
            work_days=tuple(request.work_days),
            actor_id=current_user.user_id,
            effective_from=request.effective_from,
        )
    )
