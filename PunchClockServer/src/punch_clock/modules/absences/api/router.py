from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status

from punch_clock.core.dependencies import (
    CreateAbsenceHandlerDep,
    DeleteAbsenceHandlerDep,
    ListAbsencesHandlerDep,
    ListMyAbsencesHandlerDep,
)
from punch_clock.core.security import CurrentUserDep, require_roles
from punch_clock.modules.absences.application.commands.create_absence_command import (
    CreateAbsenceCommand,
)
from punch_clock.modules.absences.application.commands.delete_absence_command import (
    DeleteAbsenceCommand,
)
from punch_clock.modules.absences.application.dtos.absence_dto import AbsenceDto
from punch_clock.modules.absences.application.queries.list_absences_query import (
    ListAbsencesQuery,
)
from punch_clock.modules.absences.application.queries.list_my_absences_query import (
    ListMyAbsencesQuery,
)
from punch_clock.modules.absences.application.requests.create_absence_request import (
    CreateAbsenceRequest,
)
from punch_clock.modules.absences.application.requests.list_absences_params import (
    ListAbsencesParams,
)
from punch_clock.modules.absences.application.responses.paged_absences_response import (
    PagedAbsencesResponse,
)
from punch_clock.modules.users.domain.user_role import UserRole

router = APIRouter(prefix="/api/absences", tags=["Absences"])
admin_only = [Depends(require_roles(UserRole.ADMIN))]


@router.get("/me")
async def list_my_absences(
    params: Annotated[ListAbsencesParams, Query()],
    current_user: CurrentUserDep,
    handler: ListMyAbsencesHandlerDep,
) -> PagedAbsencesResponse:
    return await handler.handle(
        ListMyAbsencesQuery(
            user_id=current_user.user_id,
            kind=params.kind,
            date_from=params.date_from,
            date_to=params.date_to,
            page=params.page,
            page_size=params.page_size,
        )
    )


@router.get("", dependencies=admin_only)
async def list_absences(
    params: Annotated[ListAbsencesParams, Query()],
    handler: ListAbsencesHandlerDep,
) -> PagedAbsencesResponse:
    return await handler.handle(
        ListAbsencesQuery(
            user_id=params.user_id,
            kind=params.kind,
            date_from=params.date_from,
            date_to=params.date_to,
            search=params.search,
            page=params.page,
            page_size=params.page_size,
        )
    )


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=admin_only)
async def create_absence(
    request: CreateAbsenceRequest,
    current_user: CurrentUserDep,
    handler: CreateAbsenceHandlerDep,
) -> AbsenceDto:
    return await handler.handle(
        CreateAbsenceCommand(
            user_id=request.user_id,
            kind=request.kind,
            start_date=request.start_date,
            end_date=request.end_date,
            note=request.note,
            actor_id=current_user.user_id,
        )
    )


@router.delete("/{absence_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=admin_only)
async def delete_absence(
    absence_id: UUID, current_user: CurrentUserDep, handler: DeleteAbsenceHandlerDep
) -> Response:
    await handler.handle(DeleteAbsenceCommand(absence_id=absence_id, actor_id=current_user.user_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
