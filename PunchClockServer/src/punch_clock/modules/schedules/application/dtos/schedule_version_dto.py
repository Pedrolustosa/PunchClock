from datetime import date, datetime
from uuid import UUID

from punch_clock.modules.schedules.application.dtos.wall_time import WallTimeText
from punch_clock.modules.schedules.domain.weekday import Weekday
from punch_clock.shared.schemas import CamelModel


class ScheduleVersionDto(CamelModel):
    user_id: UUID
    effective_from: date
    start_time: WallTimeText
    end_time: WallTimeText
    lunch_minutes: int
    tolerance_minutes: int
    work_days: list[Weekday]
    daily_minutes: int
    updated_at: datetime | None
