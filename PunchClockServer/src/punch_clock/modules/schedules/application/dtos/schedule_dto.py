from datetime import date, datetime
from uuid import UUID

from punch_clock.modules.schedules.application.dtos.schedule_version_dto import (
    ScheduleVersionDto,
)
from punch_clock.modules.schedules.application.dtos.wall_time import WallTimeText
from punch_clock.modules.schedules.domain.weekday import Weekday
from punch_clock.shared.schemas import CamelModel


class ScheduleDto(CamelModel):
    user_id: UUID
    start_time: WallTimeText
    end_time: WallTimeText
    lunch_minutes: int
    tolerance_minutes: int
    work_days: list[Weekday]
    daily_minutes: int
    is_default: bool
    updated_at: datetime | None
    effective_from: date | None = None
    upcoming: ScheduleVersionDto | None = None
