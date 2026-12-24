from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from punch_clock.core.dependencies import (
    CreateEmployeeHandlerDep,
    GetEmployeeHandlerDep,
    ListEmployeesHandlerDep,
    SetEmployeeActiveHandlerDep,
    UpdateEmployeeHandlerDep,
)
from punch_clock.core.security import CurrentUserDep, require_roles
from punch_clock.modules.users.application.commands.create_employee_command import (
    CreateEmployeeCommand,
)
from punch_clock.modules.users.application.commands.set_employee_active_command import (
    SetEmployeeActiveCommand,
)
from punch_clock.modules.users.application.commands.update_employee_command import (
    UpdateEmployeeCommand,
)
from punch_clock.modules.users.application.dtos.employee_dto import EmployeeDto
from punch_clock.modules.users.application.queries.get_employee_query import GetEmployeeQuery
from punch_clock.modules.users.application.queries.list_employees_query import (
    ListEmployeesQuery,
)
from punch_clock.modules.users.application.requests.create_employee_request import (
    CreateEmployeeRequest,
)
from punch_clock.modules.users.application.requests.list_employees_request import (
    ListEmployeesRequest,
)
from punch_clock.modules.users.application.requests.set_employee_active_request import (
    SetEmployeeActiveRequest,
)
from punch_clock.modules.users.application.requests.update_employee_request import (
    UpdateEmployeeRequest,
)
from punch_clock.modules.users.application.responses.paged_employees_response import (
    PagedEmployeesResponse,
)
from punch_clock.modules.users.domain.user_role import UserRole

router = APIRouter(
    prefix="/api/employees",
    tags=["Employees"],
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)


@router.get("")
async def list_employees(
    request: Annotated[ListEmployeesRequest, Query()],
    handler: ListEmployeesHandlerDep,
) -> PagedEmployeesResponse:
    return await handler.handle(
        ListEmployeesQuery(
            search=request.search,
            status=request.status,
            page=request.page,
            page_size=request.page_size,
        )
    )


@router.get("/{employee_id}")
async def get_employee(employee_id: UUID, handler: GetEmployeeHandlerDep) -> EmployeeDto:
    return await handler.handle(GetEmployeeQuery(employee_id=employee_id))


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_employee(
    request: CreateEmployeeRequest,
    current_user: CurrentUserDep,
    handler: CreateEmployeeHandlerDep,
) -> EmployeeDto:
    return await handler.handle(
        CreateEmployeeCommand(
            full_name=request.full_name,
            email=str(request.email),
            password=request.password,
            roles=tuple(request.roles),
            registration_number=request.registration_number,
            job_title=request.job_title,
            department=request.department,
            actor_id=current_user.user_id,
        )
    )


@router.put("/{employee_id}")
async def update_employee(
    employee_id: UUID,
    request: UpdateEmployeeRequest,
    current_user: CurrentUserDep,
    handler: UpdateEmployeeHandlerDep,
) -> EmployeeDto:
    return await handler.handle(
        UpdateEmployeeCommand(
            employee_id=employee_id,
            actor_id=current_user.user_id,
            full_name=request.full_name,
            email=str(request.email),
            roles=tuple(request.roles),
            registration_number=request.registration_number,
            job_title=request.job_title,
            department=request.department,
        )
    )


@router.put("/{employee_id}/active")
async def set_employee_active(
    employee_id: UUID,
    request: SetEmployeeActiveRequest,
    current_user: CurrentUserDep,
    handler: SetEmployeeActiveHandlerDep,
) -> EmployeeDto:
    return await handler.handle(
        SetEmployeeActiveCommand(
            employee_id=employee_id,
            actor_id=current_user.user_id,
            is_active=request.is_active,
        )
    )
