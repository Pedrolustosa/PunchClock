import datetime

from punch_clock.modules.punches.application.dtos.punch_dto import PunchDto
from punch_clock.modules.schedules.application.work_schedule import Weekday
from punch_clock.modules.timesheets.application.dtos.day_absence_dto import DayAbsenceDto
from punch_clock.modules.timesheets.application.dtos.day_holiday_dto import DayHolidayDto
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
    expected_seconds: int
    balance_seconds: int
    late_seconds: int
    early_leave_seconds: int
    counts_for_balance: bool
    absence: DayAbsenceDto | None = None
    is_unjustified_absence: bool = False
    holiday: DayHolidayDto | None = None
