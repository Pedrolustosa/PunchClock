from datetime import date
from typing import Protocol

from punch_clock.modules.timesheets.application.assembled_timesheet import AssembledTimesheet
from punch_clock.modules.timesheets.application.month_period import MonthPeriod
from punch_clock.modules.users.domain.user import User


class TimesheetAssembler(Protocol):
    async def assemble_timesheet(
        self, user: User, period: MonthPeriod, first_work_date: date | None
    ) -> AssembledTimesheet: ...
