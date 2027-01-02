from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from punch_clock.core.dependencies import (
    AnonymizeEmployeeHandlerDep,
    ApproveEmployeeHandlerDep,
    CreateEmployeeHandlerDep,
    GetEmployeeHandlerDep,
    ListEmployeesHandlerDep,
    ListManagersHandlerDep,
    RejectEmployeeHandlerDep,
    SetEmployeeActiveHandlerDep,
    UpdateEmployeeHandlerDep,
)
from punch_clock.core.security import ActorDep, CurrentUserDep, require_roles
from punch_clock.modules.users.application.commands.anonymize_employee_command import (
    AnonymizeEmployeeCommand,
)
from punch_clock.modules.users.application.commands.approve_registration_command import (
    ApproveRegistrationCommand,
)
from punch_clock.modules.users.application.commands.create_employee_command import (
    CreateEmployeeCommand,
)
from punch_clock.modules.users.application.commands.reject_registration_command import (
    RejectRegistrationCommand,
)
from punch_clock.modules.users.application.commands.set_employee_active_command import (
    SetEmployeeActiveCommand,
)
from punch_clock.modules.users.application.commands.update_employee_command import (
    UpdateEmployeeCommand,
)
from punch_clock.modules.users.application.dtos.anonymization_result_dto import (
    AnonymizationResultDto,
)
from punch_clock.modules.users.application.dtos.employee_dto import EmployeeDto
from punch_clock.modules.users.application.queries.get_employee_query import GetEmployeeQuery
from punch_clock.modules.users.application.queries.list_employees_query import (
    ListEmployeesQuery,
)
from punch_clock.modules.users.application.queries.list_managers_query import ListManagersQuery
from punch_clock.modules.users.application.requests.anonymize_request import AnonymizeRequest
from punch_clock.modules.users.application.requests.create_employee_request import (
    CreateEmployeeRequest,
)
from punch_clock.modules.users.application.requests.list_employees_request import (
    ListEmployeesRequest,
)
from punch_clock.modules.users.application.requests.reject_registration_request import (
    RejectRegistrationRequest,
)
from punch_clock.modules.users.application.requests.set_employee_active_request import (
    SetEmployeeActiveRequest,
)
from punch_clock.modules.users.application.requests.update_employee_request import (
    UpdateEmployeeRequest,
)
from punch_clock.modules.users.application.responses.managers_response import ManagersResponse
from punch_clock.modules.users.application.responses.paged_employees_response import (
    PagedEmployeesResponse,
)
from punch_clock.modules.users.domain.anonymization_source import AnonymizationSource
from punch_clock.modules.users.domain.registration_status import RegistrationStatus
from punch_clock.modules.users.domain.user_role import COMPANY_ROLES, REVIEWER_ROLES, UserRole

router = APIRouter(prefix="/api/employees", tags=["Employees"])
admin_only = [Depends(require_roles(UserRole.ADMIN))]
hr_staff = [Depends(require_roles(*COMPANY_ROLES))]
team_readers = [Depends(require_roles(*REVIEWER_ROLES))]


@router.get("", dependencies=team_readers)
async def list_employees(
    request: Annotated[ListEmployeesRequest, Query()],
    actor: ActorDep,
    handler: ListEmployeesHandlerDep,
) -> PagedEmployeesResponse:
    return await handler.handle(
        ListEmployeesQuery(
            search=request.search,
            status=request.status,
            page=request.page,
            page_size=request.page_size,
            manager_id=request.manager_id,
            registration_status=request.registration_status or RegistrationStatus.APPROVED,
            include_anonymized=request.include_anonymized,
            actor=actor,
        )
    )


@router.get("/managers", dependencies=hr_staff)
async def list_managers(handler: ListManagersHandlerDep) -> ManagersResponse:
    return await handler.handle(ListManagersQuery())


@router.get("/{employee_id}", dependencies=team_readers)
async def get_employee(
    employee_id: UUID, actor: ActorDep, handler: GetEmployeeHandlerDep
) -> EmployeeDto:
    return await handler.handle(GetEmployeeQuery(employee_id=employee_id, actor=actor))


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=hr_staff)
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
            manager_id=request.manager_id,
            actor_roles=frozenset(current_user.roles),
        )
    )


@router.put("/{employee_id}", dependencies=hr_staff)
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
            manager_id=request.manager_id,
            actor_roles=frozenset(current_user.roles),
        )
    )


@router.put("/{employee_id}/active", dependencies=admin_only)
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


@router.post("/{employee_id}/approve", dependencies=hr_staff)
async def approve_employee(
    employee_id: UUID, actor: ActorDep, handler: ApproveEmployeeHandlerDep
) -> EmployeeDto:
    return await handler.handle(ApproveRegistrationCommand(employee_id=employee_id, actor=actor))


@router.post("/{employee_id}/reject", dependencies=hr_staff)
async def reject_employee(
    employee_id: UUID,
    actor: ActorDep,
    handler: RejectEmployeeHandlerDep,
    request: RejectRegistrationRequest | None = None,
) -> EmployeeDto:
    return await handler.handle(
        RejectRegistrationCommand(
            employee_id=employee_id,
            reason=request.reason if request else None,
            actor=actor,
        )
    )


@router.post("/{employee_id}/anonymize", dependencies=admin_only)
async def anonymize_employee(
    employee_id: UUID,
    request: AnonymizeRequest,
    current_user: CurrentUserDep,
    handler: AnonymizeEmployeeHandlerDep,
) -> AnonymizationResultDto:
    return await handler.handle(
        AnonymizeEmployeeCommand(
            employee_id=employee_id,
            actor_id=current_user.user_id,
            reason=request.reason_code,
            source=AnonymizationSource.API,
            override_retention=request.override_retention,
        )
    )
