from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from punch_clock.core.dependencies import (
    GetEmployeeTimesheetHandlerDep,
    GetMyTimesheetHandlerDep,
)
from punch_clock.core.security import ActorDep, CurrentUserDep, require_roles
from punch_clock.modules.timesheets.application.queries.get_employee_timesheet_query import (
    GetEmployeeTimesheetQuery,
)
from punch_clock.modules.timesheets.application.queries.get_my_timesheet_query import (
    GetMyTimesheetQuery,
)
from punch_clock.modules.timesheets.application.requests.timesheet_query_params import (
    TimesheetQueryParams,
)
from punch_clock.modules.timesheets.application.responses.timesheet_response import (
    TimesheetResponse,
)
from punch_clock.modules.users.domain.user_role import UserRole

router = APIRouter(prefix="/api/timesheets", tags=["Timesheets"])


@router.get("/me")
async def get_my_timesheet(
    params: Annotated[TimesheetQueryParams, Query()],
    current_user: CurrentUserDep,
    handler: GetMyTimesheetHandlerDep,
) -> TimesheetResponse:
    return await handler.handle(
        GetMyTimesheetQuery(user_id=current_user.user_id, month=params.month)
    )


@router.get("/{user_id}", dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER))])
async def get_employee_timesheet(
    user_id: UUID,
    params: Annotated[TimesheetQueryParams, Query()],
    actor: ActorDep,
    handler: GetEmployeeTimesheetHandlerDep,
) -> TimesheetResponse:
    return await handler.handle(
        GetEmployeeTimesheetQuery(user_id=user_id, month=params.month, actor=actor)
    )
