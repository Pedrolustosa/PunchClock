from uuid import UUID

from punch_clock.modules.timesheets.application.dtos.timesheet_closure_dto import (
    TimesheetClosureDto,
)
from punch_clock.modules.timesheets.application.dtos.timesheet_day_dto import TimesheetDayDto
from punch_clock.modules.timesheets.application.dtos.timesheet_totals_dto import (
    TimesheetTotalsDto,
)
from punch_clock.shared.schemas import CamelModel


class TimesheetResponse(CamelModel):
    user_id: UUID
    full_name: str
    month: str
    time_zone: str
    days: list[TimesheetDayDto]
    totals: TimesheetTotalsDto
    closure: TimesheetClosureDto | None = None
