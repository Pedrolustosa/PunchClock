from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response, status

from punch_clock.core.dependencies import (
    CloseMonthHandlerDep,
    GetClosureHandlerDep,
    ListClosuresHandlerDep,
    PreviewClosureHandlerDep,
    ReopenMonthHandlerDep,
)
from punch_clock.core.security import CurrentUserDep, require_roles
from punch_clock.modules.closures.application.commands.close_month_command import (
    CloseMonthCommand,
)
from punch_clock.modules.closures.application.commands.reopen_month_command import (
    ReopenMonthCommand,
)
from punch_clock.modules.closures.application.queries.get_closure_query import GetClosureQuery
from punch_clock.modules.closures.application.queries.list_closures_query import (
    ListClosuresQuery,
)
from punch_clock.modules.closures.application.queries.preview_closure_query import (
    PreviewClosureQuery,
)
from punch_clock.modules.closures.application.requests.close_month_request import (
    CloseMonthRequest,
)
from punch_clock.modules.closures.application.responses.closure_detail_response import (
    ClosureDetailResponse,
)
from punch_clock.modules.closures.application.responses.closure_preview_response import (
    ClosurePreviewResponse,
)
from punch_clock.modules.closures.application.responses.closures_response import (
    ClosuresResponse,
)
from punch_clock.modules.closures.domain.month_key import MONTH_PATTERN
from punch_clock.modules.users.domain.user_role import UserRole

router = APIRouter(prefix="/api/closures", tags=["Closures"])
admin_only = [Depends(require_roles(UserRole.ADMIN))]

MonthPath = Annotated[str, Path(pattern=MONTH_PATTERN)]
MonthQuery = Annotated[str, Query(pattern=MONTH_PATTERN)]


@router.get("", dependencies=admin_only)
async def list_closures(handler: ListClosuresHandlerDep) -> ClosuresResponse:
    return await handler.handle(ListClosuresQuery())


@router.get("/preview", dependencies=admin_only)
async def preview_closure(
    month: MonthQuery, handler: PreviewClosureHandlerDep
) -> ClosurePreviewResponse:
    return await handler.handle(PreviewClosureQuery(month=month))


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=admin_only)
async def close_month(
    request: CloseMonthRequest,
    current_user: CurrentUserDep,
    handler: CloseMonthHandlerDep,
) -> ClosureDetailResponse:
    return await handler.handle(
        CloseMonthCommand(month=request.month, actor_id=current_user.user_id)
    )


@router.get("/{month}", dependencies=admin_only)
async def get_closure(month: MonthPath, handler: GetClosureHandlerDep) -> ClosureDetailResponse:
    return await handler.handle(GetClosureQuery(month=month))


@router.delete("/{month}", status_code=status.HTTP_204_NO_CONTENT, dependencies=admin_only)
async def reopen_month(
    month: MonthPath, current_user: CurrentUserDep, handler: ReopenMonthHandlerDep
) -> Response:
    await handler.handle(ReopenMonthCommand(month=month, actor_id=current_user.user_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
