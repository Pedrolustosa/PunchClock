from dataclasses import dataclass

from punch_clock.modules.schedules.application.work_schedule import WorkSchedule
from punch_clock.modules.timesheets.application.dtos.timesheet_totals_dto import (
    TimesheetTotalsDto,
)


@dataclass(frozen=True, slots=True)
class MonthSummary:
    totals: TimesheetTotalsDto
    schedule: WorkSchedule
    schedule_changes: tuple[WorkSchedule, ...] = ()
