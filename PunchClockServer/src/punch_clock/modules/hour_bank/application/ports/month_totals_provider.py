from collections.abc import Collection, Mapping
from datetime import date
from typing import Protocol
from uuid import UUID

from punch_clock.modules.timesheets.application.dtos.timesheet_totals_dto import (
    TimesheetTotalsDto,
)
from punch_clock.modules.timesheets.application.month_period import MonthPeriod


class MonthTotalsProvider(Protocol):
    async def month_totals_for(
        self,
        requests: Collection[tuple[UUID, MonthPeriod]],
        first_work_dates: Mapping[UUID, date | None],
    ) -> dict[tuple[UUID, MonthPeriod], TimesheetTotalsDto]: ...
