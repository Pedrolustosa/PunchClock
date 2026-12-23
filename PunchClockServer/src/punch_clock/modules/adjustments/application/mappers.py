from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from punch_clock.modules.adjustments.application.dtos.adjustment_dto import AdjustmentDto
from punch_clock.modules.adjustments.application.dtos.admin_adjustment_dto import (
    AdjustmentEmployeeDto,
    AdminAdjustmentDto,
)
from punch_clock.modules.adjustments.domain.adjustment_request import AdjustmentRequest
from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository
from punch_clock.modules.users.application.ports.user_repository import UserRepository


@dataclass(frozen=True, slots=True)
class Lookups:
    times: dict[UUID, datetime]
    users: dict[UUID, AdjustmentEmployeeDto]

    def current_time(self, request: AdjustmentRequest) -> datetime | None:
        return self.times.get(request.punch_id) if request.punch_id else None

    def decided_by_name(self, request: AdjustmentRequest) -> str | None:
        user = self.users.get(request.decided_by) if request.decided_by else None
        return user.full_name if user else None


def to_adjustment_dto(
    request: AdjustmentRequest,
    current_punched_at: datetime | None,
    decided_by_name: str | None = None,
) -> AdjustmentDto:
    return AdjustmentDto(
        id=request.id,
        work_date=request.work_date,
        kind=request.kind,
        punch_type=request.punch_type,
        punch_id=request.punch_id,
        current_punched_at=current_punched_at,
        requested_at=request.requested_at,
        reason=request.reason,
        status=request.status,
        created_at=request.created_at,
        updated_at=request.updated_at,
        decided_at=request.decided_at,
        decided_by_name=decided_by_name,
        decision_note=request.decision_note,
    )


def to_admin_adjustment_dto(request: AdjustmentRequest, lookups: Lookups) -> AdminAdjustmentDto:
    base = to_adjustment_dto(
        request, lookups.current_time(request), lookups.decided_by_name(request)
    )
    return AdminAdjustmentDto(**dict(base), employee=lookups.users[request.user_id])


async def load_lookups(
    requests: Sequence[AdjustmentRequest],
    punches: PunchRepository,
    users: UserRepository | None,
    include_owners: bool = False,
) -> Lookups:
    punch_ids = {request.punch_id for request in requests if request.punch_id is not None}
    found = await punches.list_by_ids(punch_ids) if punch_ids else []
    user_ids = {request.decided_by for request in requests if request.decided_by is not None}
    if include_owners:
        user_ids |= {request.user_id for request in requests}
    people = await users.list_by_ids(user_ids) if users is not None and user_ids else []
    return Lookups(
        times={punch.id: punch.punched_at for punch in found},
        users={
            user.id: AdjustmentEmployeeDto(id=user.id, full_name=user.full_name, email=user.email)
            for user in people
        },
    )


async def to_adjustment_dtos(
    requests: Sequence[AdjustmentRequest],
    punches: PunchRepository,
    users: UserRepository | None = None,
) -> list[AdjustmentDto]:
    lookups = await load_lookups(requests, punches, users)
    return [
        to_adjustment_dto(request, lookups.current_time(request), lookups.decided_by_name(request))
        for request in requests
    ]


async def to_admin_adjustment_dtos(
    requests: Sequence[AdjustmentRequest],
    punches: PunchRepository,
    users: UserRepository,
) -> list[AdminAdjustmentDto]:
    lookups = await load_lookups(requests, punches, users, include_owners=True)
    return [to_admin_adjustment_dto(request, lookups) for request in requests]
