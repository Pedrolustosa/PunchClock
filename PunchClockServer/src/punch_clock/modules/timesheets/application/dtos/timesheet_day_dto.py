import datetime

from punch_clock.modules.punches.application.dtos.punch_dto import PunchDto
from punch_clock.modules.schedules.application.work_schedule import Weekday
from punch_clock.shared.schemas import CamelModel


class TimesheetDayDto(CamelModel):
    date: datetime.date
    weekday: Weekday
    is_work_day: bool
    is_today: bool
    is_future: bool
    punches: list[PunchDto]
    worked_seconds: int
    lunch_seconds: int
    is_incomplete: bool
