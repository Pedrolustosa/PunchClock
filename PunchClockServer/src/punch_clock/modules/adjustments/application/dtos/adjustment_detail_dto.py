from datetime import datetime

from punch_clock.modules.adjustments.application.dtos.admin_adjustment_dto import (
    AdminAdjustmentDto,
)
from punch_clock.modules.punches.application.day_validation import PunchType
from punch_clock.shared.schemas import CamelModel


class DayPunchDto(CamelModel):
    type: PunchType
    punched_at: datetime


class AdjustmentDetailDto(AdminAdjustmentDto):
    day_before: list[DayPunchDto] | None
    day_after: list[DayPunchDto] | None
    is_applicable: bool
    invalid_reason: str | None
