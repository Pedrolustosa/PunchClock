from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from punch_clock.core.dependencies import (
    ApproveAdjustmentHandlerDep,
    CancelAdjustmentHandlerDep,
    CreateAdjustmentHandlerDep,
    GetAdjustmentDetailHandlerDep,
    GetMyAdjustmentHandlerDep,
    GetPendingCountHandlerDep,
    ListAllAdjustmentsHandlerDep,
    ListMyAdjustmentsHandlerDep,
    RejectAdjustmentHandlerDep,
)
from punch_clock.core.security import ActorDep, CurrentUserDep, require_roles
from punch_clock.modules.adjustments.application.commands.approve_adjustment_command import (
    ApproveAdjustmentCommand,
)
from punch_clock.modules.adjustments.application.commands.cancel_adjustment_command import (
    CancelAdjustmentCommand,
)
from punch_clock.modules.adjustments.application.commands.create_adjustment_command import (
    CreateAdjustmentCommand,
)
from punch_clock.modules.adjustments.application.commands.reject_adjustment_command import (
    RejectAdjustmentCommand,
)
from punch_clock.modules.adjustments.application.dtos.adjustment_detail_dto import (
    AdjustmentDetailDto,
)
from punch_clock.modules.adjustments.application.dtos.adjustment_dto import AdjustmentDto
from punch_clock.modules.adjustments.application.dtos.admin_adjustment_dto import (
    AdminAdjustmentDto,
)
from punch_clock.modules.adjustments.application.dtos.pending_count_dto import PendingCountDto
from punch_clock.modules.adjustments.application.queries.get_adjustment_detail_query import (
    GetAdjustmentDetailQuery,
)
from punch_clock.modules.adjustments.application.queries.get_my_adjustment_query import (
    GetMyAdjustmentQuery,
)
from punch_clock.modules.adjustments.application.queries.get_pending_count_query import (
    GetPendingCountQuery,
)
from punch_clock.modules.adjustments.application.queries.list_all_adjustments_query import (
    ListAllAdjustmentsQuery,
)
from punch_clock.modules.adjustments.application.queries.list_my_adjustments_query import (
    ListMyAdjustmentsQuery,
)
from punch_clock.modules.adjustments.application.requests.create_adjustment_request import (
    CreateAdjustmentRequest,
)
from punch_clock.modules.adjustments.application.requests.decide_adjustment_request import (
    ApproveAdjustmentRequest,
    RejectAdjustmentRequest,
)
from punch_clock.modules.adjustments.application.requests.list_adjustments_params import (
    ListAdjustmentsParams,
)
from punch_clock.modules.adjustments.application.requests.list_all_adjustments_params import (
    ListAllAdjustmentsParams,
)
from punch_clock.modules.adjustments.application.responses.paged_adjustments_response import (
    PagedAdjustmentsResponse,
)
from punch_clock.modules.adjustments.application.responses.paged_admin_adjustments_response import (
    PagedAdminAdjustmentsResponse,
)
from punch_clock.modules.users.domain.user_role import UserRole

router = APIRouter(prefix="/api/adjustments", tags=["Adjustments"])
reviewers = [Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER))]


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


@router.get("/pending-count", dependencies=reviewers)
async def get_pending_count(actor: ActorDep, handler: GetPendingCountHandlerDep) -> PendingCountDto:
    return await handler.handle(GetPendingCountQuery(actor=actor))


@router.get("", dependencies=reviewers)
async def list_all_adjustments(
    params: Annotated[ListAllAdjustmentsParams, Query()],
    actor: ActorDep,
    handler: ListAllAdjustmentsHandlerDep,
) -> PagedAdminAdjustmentsResponse:
    return await handler.handle(
        ListAllAdjustmentsQuery(
            status=params.status,
            search=params.search,
            page=params.page,
            page_size=params.page_size,
            actor=actor,
        )
    )


@router.get("/{adjustment_id}", dependencies=reviewers)
async def get_adjustment_detail(
    adjustment_id: UUID,
    actor: ActorDep,
    handler: GetAdjustmentDetailHandlerDep,
) -> AdjustmentDetailDto:
    return await handler.handle(GetAdjustmentDetailQuery(adjustment_id=adjustment_id, actor=actor))


@router.post("/{adjustment_id}/approve", dependencies=reviewers)
async def approve_adjustment(
    adjustment_id: UUID,
    actor: ActorDep,
    handler: ApproveAdjustmentHandlerDep,
    request: ApproveAdjustmentRequest | None = None,
) -> AdminAdjustmentDto:
    return await handler.handle(
        ApproveAdjustmentCommand(
            adjustment_id=adjustment_id,
            actor=actor,
            note=request.note if request else None,
        )
    )


@router.post("/{adjustment_id}/reject", dependencies=reviewers)
async def reject_adjustment(
    adjustment_id: UUID,
    request: RejectAdjustmentRequest,
    actor: ActorDep,
    handler: RejectAdjustmentHandlerDep,
) -> AdminAdjustmentDto:
    return await handler.handle(
        RejectAdjustmentCommand(
            adjustment_id=adjustment_id,
            actor=actor,
            note=request.note,
        )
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
