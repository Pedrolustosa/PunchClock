from dataclasses import dataclass
from datetime import date, time
from uuid import UUID

from punch_clock.modules.adjustments.domain.adjustment_kind import AdjustmentKind
from punch_clock.modules.punches.application.day_validation import PunchType


@dataclass(frozen=True, slots=True)
class CreateAdjustmentCommand:
    user_id: UUID
    kind: AdjustmentKind
    work_date: date
    punch_type: PunchType | None
    punch_id: UUID | None
    requested_time: time | None
    reason: str
