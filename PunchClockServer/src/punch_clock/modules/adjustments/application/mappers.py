from collections.abc import Sequence
from datetime import datetime

from punch_clock.modules.adjustments.application.dtos.adjustment_dto import AdjustmentDto
from punch_clock.modules.adjustments.domain.adjustment_request import AdjustmentRequest
from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository


def to_adjustment_dto(
    request: AdjustmentRequest, current_punched_at: datetime | None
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
    )


async def to_adjustment_dtos(
    requests: Sequence[AdjustmentRequest], punches: PunchRepository
) -> list[AdjustmentDto]:
    punch_ids = {request.punch_id for request in requests if request.punch_id is not None}
    found = await punches.list_by_ids(punch_ids) if punch_ids else []
    times = {punch.id: punch.punched_at for punch in found}
    return [
        to_adjustment_dto(request, times.get(request.punch_id) if request.punch_id else None)
        for request in requests
    ]
