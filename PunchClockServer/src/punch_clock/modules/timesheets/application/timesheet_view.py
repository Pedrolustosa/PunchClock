from dataclasses import dataclass

from punch_clock.modules.schedules.application.work_schedule import WorkSchedule
from punch_clock.modules.timesheets.application.responses.timesheet_response import (
    TimesheetResponse,
)


@dataclass(frozen=True, slots=True)
class TimesheetView:
    timesheet: TimesheetResponse
    schedule: WorkSchedule
