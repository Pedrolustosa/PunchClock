from collections.abc import Sequence

from punch_clock.modules.adjustments.domain.adjustment_request import AdjustmentRequest
from punch_clock.modules.adjustments.domain.apply_adjustment import apply_adjustment
from punch_clock.modules.adjustments.domain.exceptions import AdjustmentInvalidDayError
from punch_clock.modules.adjustments.domain.punch_snapshot import PunchSnapshot
from punch_clock.modules.punches.application.day_validation import validate_day_punches


def check_adjustment(
    day_punches: Sequence[PunchSnapshot], request: AdjustmentRequest
) -> list[PunchSnapshot]:
    after = apply_adjustment(day_punches, request)
    reason = validate_day_punches([(punch.type, punch.punched_at) for punch in after])
    if reason is not None:
        raise AdjustmentInvalidDayError(reason)
    return after
