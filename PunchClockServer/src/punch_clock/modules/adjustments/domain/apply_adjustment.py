from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime

from punch_clock.modules.adjustments.domain.adjustment_kind import AdjustmentKind
from punch_clock.modules.adjustments.domain.adjustment_request import AdjustmentRequest
from punch_clock.modules.adjustments.domain.exceptions import InvalidAdjustmentError
from punch_clock.modules.adjustments.domain.punch_snapshot import PunchSnapshot
from punch_clock.modules.punches.application.day_validation import PUNCH_ORDER


def _requested_at(request: AdjustmentRequest) -> datetime:
    if request.requested_at is None:
        raise InvalidAdjustmentError("The requested time is required.")
    return request.requested_at


def _ensure_target(day_punches: Sequence[PunchSnapshot], request: AdjustmentRequest) -> None:
    if not any(punch.punch_id == request.punch_id for punch in day_punches):
        raise InvalidAdjustmentError("The punch to adjust is not part of this day.")


def apply_adjustment(
    day_punches: Sequence[PunchSnapshot], request: AdjustmentRequest
) -> list[PunchSnapshot]:
    if request.kind == AdjustmentKind.ADD:
        if request.punch_type is None:
            raise InvalidAdjustmentError("The punch type is required to add a punch.")
        result = [*day_punches, PunchSnapshot(request.punch_type, _requested_at(request))]
    elif request.kind == AdjustmentKind.CHANGE:
        _ensure_target(day_punches, request)
        requested_at = _requested_at(request)
        result = [
            replace(punch, punched_at=requested_at) if punch.punch_id == request.punch_id else punch
            for punch in day_punches
        ]
    else:
        _ensure_target(day_punches, request)
        result = [punch for punch in day_punches if punch.punch_id != request.punch_id]
    return sorted(result, key=lambda punch: PUNCH_ORDER.index(punch.type))
