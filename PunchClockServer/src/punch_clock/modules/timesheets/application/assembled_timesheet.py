from dataclasses import dataclass

from punch_clock.modules.timesheets.application.dtos.timesheet_day_dto import TimesheetDayDto
from punch_clock.modules.timesheets.application.dtos.timesheet_totals_dto import (
    TimesheetTotalsDto,
)


@dataclass(frozen=True, slots=True)
class AssembledTimesheet:
    days: list[TimesheetDayDto]
    totals: TimesheetTotalsDto
