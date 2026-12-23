from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status

from punch_clock.core.dependencies import (
    CancelAdjustmentHandlerDep,
    CreateAdjustmentHandlerDep,
    GetMyAdjustmentHandlerDep,
    ListMyAdjustmentsHandlerDep,
)
from punch_clock.core.security import CurrentUserDep
from punch_clock.modules.adjustments.application.commands.cancel_adjustment_command import (
    CancelAdjustmentCommand,
)
from punch_clock.modules.adjustments.application.commands.create_adjustment_command import (
    CreateAdjustmentCommand,
)
from punch_clock.modules.adjustments.application.dtos.adjustment_dto import AdjustmentDto
from punch_clock.modules.adjustments.application.queries.get_my_adjustment_query import (
    GetMyAdjustmentQuery,
)
from punch_clock.modules.adjustments.application.queries.list_my_adjustments_query import (
    ListMyAdjustmentsQuery,
)
from punch_clock.modules.adjustments.application.requests.create_adjustment_request import (
    CreateAdjustmentRequest,
)
from punch_clock.modules.adjustments.application.requests.list_adjustments_params import (
    ListAdjustmentsParams,
)
from punch_clock.modules.adjustments.application.responses.paged_adjustments_response import (
    PagedAdjustmentsResponse,
)

router = APIRouter(prefix="/api/adjustments", tags=["Adjustments"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_adjustment(
    request: CreateAdjustmentRequest,
    current_user: CurrentUserDep,
    handler: CreateAdjustmentHandlerDep,
) -> AdjustmentDto:
    return await handler.handle(
        CreateAdjustmentCommand(
            user_id=current_user.user_id,
            kind=request.kind,
            work_date=request.work_date,
            punch_type=request.punch_type,
            punch_id=request.punch_id,
            requested_time=request.requested_wall_time,
            reason=request.reason,
        )
    )


@router.get("/me")
async def list_my_adjustments(
    params: Annotated[ListAdjustmentsParams, Query()],
    current_user: CurrentUserDep,
    handler: ListMyAdjustmentsHandlerDep,
) -> PagedAdjustmentsResponse:
    return await handler.handle(
        ListMyAdjustmentsQuery(
            user_id=current_user.user_id,
            status=params.status,
            page=params.page,
            page_size=params.page_size,
        )
    )


@router.get("/me/{adjustment_id}")
async def get_my_adjustment(
    adjustment_id: UUID,
    current_user: CurrentUserDep,
    handler: GetMyAdjustmentHandlerDep,
) -> AdjustmentDto:
    return await handler.handle(
        GetMyAdjustmentQuery(user_id=current_user.user_id, adjustment_id=adjustment_id)
    )


@router.post("/{adjustment_id}/cancel")
async def cancel_adjustment(
    adjustment_id: UUID,
    current_user: CurrentUserDep,
    handler: CancelAdjustmentHandlerDep,
) -> AdjustmentDto:
    return await handler.handle(
        CancelAdjustmentCommand(user_id=current_user.user_id, adjustment_id=adjustment_id)
    )
