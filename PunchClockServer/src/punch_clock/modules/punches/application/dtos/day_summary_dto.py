from datetime import datetime

from punch_clock.modules.punches.domain.day_status import DayStatus
from punch_clock.shared.schemas import CamelModel


class DaySummaryDto(CamelModel):
    status: DayStatus
    worked_seconds: int
    lunch_seconds: int
    first_entry_at: datetime | None
    last_punch_at: datetime | None
