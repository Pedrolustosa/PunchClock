from uuid import UUID

from fastapi import APIRouter, Depends, status

from punch_clock.core.dependencies import (
    CreateHourBankEntryHandlerDep,
    GetHourBankHandlerDep,
)
from punch_clock.core.security import ActorDep, CurrentUserDep, require_roles
from punch_clock.modules.hour_bank.application.commands.create_hour_bank_entry_command import (
    CreateHourBankEntryCommand,
)
from punch_clock.modules.hour_bank.application.dtos.hour_bank_entry_dto import HourBankEntryDto
from punch_clock.modules.hour_bank.application.queries.get_employee_hour_bank_query import (
    GetEmployeeHourBankQuery,
)
from punch_clock.modules.hour_bank.application.queries.get_my_hour_bank_query import (
    GetMyHourBankQuery,
)
from punch_clock.modules.hour_bank.application.requests.create_hour_bank_entry_request import (
    CreateHourBankEntryRequest,
)
from punch_clock.modules.hour_bank.application.responses.hour_bank_response import (
    HourBankResponse,
)
from punch_clock.modules.users.domain.user_role import COMPANY_ROLES, REVIEWER_ROLES

router = APIRouter(prefix="/api/hour-bank", tags=["HourBank"])


@router.get("/me")
async def get_my_hour_bank(
    current_user: CurrentUserDep,
    handler: GetHourBankHandlerDep,
) -> HourBankResponse:
    return await handler.handle(GetMyHourBankQuery(user_id=current_user.user_id))


@router.get("/{user_id}", dependencies=[Depends(require_roles(*REVIEWER_ROLES))])
async def get_employee_hour_bank(
    user_id: UUID,
    actor: ActorDep,
    handler: GetHourBankHandlerDep,
) -> HourBankResponse:
    return await handler.handle(GetEmployeeHourBankQuery(user_id=user_id, actor=actor))


@router.post(
    "/{user_id}/entries",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(*COMPANY_ROLES))],
)
async def create_hour_bank_entry(
    user_id: UUID,
    request: CreateHourBankEntryRequest,
    current_user: CurrentUserDep,
    handler: CreateHourBankEntryHandlerDep,
) -> HourBankEntryDto:
    return await handler.handle(
        CreateHourBankEntryCommand(
            user_id=user_id,
            actor_id=current_user.user_id,
            kind=request.kind,
            minutes=request.minutes,
            work_date=request.work_date,
            reason=request.reason,
        )
    )
