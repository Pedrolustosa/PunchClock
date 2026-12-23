from datetime import date, datetime
from uuid import UUID

from punch_clock.modules.adjustments.domain.adjustment_kind import AdjustmentKind
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.punches.application.day_validation import PunchType
from punch_clock.shared.schemas import CamelModel


class AdjustmentDto(CamelModel):
    id: UUID
    work_date: date
    kind: AdjustmentKind
    punch_type: PunchType | None
    punch_id: UUID | None
    current_punched_at: datetime | None
    requested_at: datetime | None
    reason: str
    status: AdjustmentStatus
    created_at: datetime
    updated_at: datetime
    decided_at: datetime | None = None
    decided_by_name: str | None = None
    decision_note: str | None = None
