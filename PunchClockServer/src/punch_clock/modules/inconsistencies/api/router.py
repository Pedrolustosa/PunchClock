from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from punch_clock.core.dependencies import (
    DismissFindingHandlerDep,
    ExplainFindingHandlerDep,
    ListFindingsHandlerDep,
    RestoreFindingHandlerDep,
)
from punch_clock.core.security import ActorDep, require_roles
from punch_clock.modules.inconsistencies.application.commands.dismiss_finding_command import (
    DismissFindingCommand,
)
from punch_clock.modules.inconsistencies.application.commands.explain_finding_command import (
    ExplainFindingCommand,
)
from punch_clock.modules.inconsistencies.application.commands.restore_finding_command import (
    RestoreFindingCommand,
)
from punch_clock.modules.inconsistencies.application.dtos.explanation_dto import ExplanationDto
from punch_clock.modules.inconsistencies.application.queries.list_findings_query import (
    ListFindingsQuery,
)
from punch_clock.modules.inconsistencies.application.requests.dismiss_finding_request import (
    DismissFindingRequest,
)
from punch_clock.modules.inconsistencies.application.requests.explain_finding_request import (
    ExplainFindingRequest,
)
from punch_clock.modules.inconsistencies.application.requests.list_findings_params import (
    ListFindingsParams,
)
from punch_clock.modules.inconsistencies.application.requests.restore_finding_params import (
    RestoreFindingParams,
)
from punch_clock.modules.inconsistencies.application.responses.paged_findings_response import (
    PagedFindingsResponse,
)
from punch_clock.modules.users.domain.user_role import UserRole

router = APIRouter(
    prefix="/api/inconsistencies",
    tags=["Inconsistencies"],
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER))],
)


@router.get("")
async def list_findings(
    params: Annotated[ListFindingsParams, Query()],
    actor: ActorDep,
    handler: ListFindingsHandlerDep,
) -> PagedFindingsResponse:
    return await handler.handle(
        ListFindingsQuery(
            actor=actor,
            date_from=params.date_from,
            date_to=params.date_to,
            user_id=params.user_id,
            department=params.department,
            severity=params.severity,
            code=params.code,
            include_dismissed=params.include_dismissed,
            page=params.page,
            page_size=params.page_size,
        )
    )


@router.post("/dismiss", status_code=status.HTTP_204_NO_CONTENT)
async def dismiss_finding(
    request: DismissFindingRequest, actor: ActorDep, handler: DismissFindingHandlerDep
) -> None:
    await handler.handle(
        DismissFindingCommand(
            actor=actor,
            user_id=request.user_id,
            work_date=request.work_date,
            code=request.code,
            note=request.note,
        )
    )


@router.delete("/dismiss", status_code=status.HTTP_204_NO_CONTENT)
async def restore_finding(
    params: Annotated[RestoreFindingParams, Query()],
    actor: ActorDep,
    handler: RestoreFindingHandlerDep,
) -> None:
    await handler.handle(
        RestoreFindingCommand(
            actor=actor, user_id=params.user_id, work_date=params.work_date, code=params.code
        )
    )


@router.post("/explain")
async def explain_finding(
    request: ExplainFindingRequest, actor: ActorDep, handler: ExplainFindingHandlerDep
) -> ExplanationDto:
    return await handler.handle(
        ExplainFindingCommand(
            actor=actor, user_id=request.user_id, work_date=request.work_date, code=request.code
        )
    )
