from datetime import datetime, time
from typing import Annotated
from uuid import UUID

from pydantic import PlainSerializer

from punch_clock.modules.schedules.domain.weekday import Weekday
from punch_clock.shared.schemas import CamelModel

WallTimeText = Annotated[
    time,
    PlainSerializer(lambda value: value.strftime("%H:%M"), return_type=str),
]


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
