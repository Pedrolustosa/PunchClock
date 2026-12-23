from typing import Protocol
from uuid import UUID

from punch_clock.modules.timesheets.application.dtos.timesheet_totals_dto import (
    TimesheetTotalsDto,
)
from punch_clock.modules.timesheets.application.month_period import MonthPeriod


class MonthTotalsProvider(Protocol):
    async def month_totals(self, user_id: UUID, period: MonthPeriod) -> TimesheetTotalsDto: ...
