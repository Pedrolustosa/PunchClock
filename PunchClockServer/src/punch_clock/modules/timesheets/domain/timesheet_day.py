from dataclasses import dataclass
from datetime import date, timedelta

from punch_clock.modules.punches.application.day_summary import Punch
from punch_clock.modules.schedules.application.work_schedule import Weekday
from punch_clock.modules.timesheets.domain.absence_mark import AbsenceMark
from punch_clock.modules.timesheets.domain.day_calculation import DayCalculation
from punch_clock.modules.timesheets.domain.holiday_mark import HolidayMark


@dataclass(frozen=True, slots=True)
class TimesheetDay:
    day: date
    weekday: Weekday
    is_work_day: bool
    is_today: bool
    is_future: bool
    punches: tuple[Punch, ...]
    worked: timedelta
    lunch: timedelta
    is_incomplete: bool
    calculation: DayCalculation
    absence: AbsenceMark | None = None
    holiday: HolidayMark | None = None
