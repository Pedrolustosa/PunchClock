from collections.abc import Mapping, Sequence
from datetime import date
from typing import Protocol
from uuid import UUID

from punch_clock.modules.timesheets.application.assembled_timesheet import AssembledTimesheet
from punch_clock.modules.timesheets.application.month_period import MonthPeriod
from punch_clock.modules.users.domain.user import User


class TimesheetAssembler(Protocol):
    async def assemble_timesheet(
        self, user: User, period: MonthPeriod, first_work_date: date | None
    ) -> AssembledTimesheet: ...

    async def assemble_timesheets(
        self,
        users: Sequence[User],
        period: MonthPeriod,
        first_work_dates: Mapping[UUID, date | None],
    ) -> dict[UUID, AssembledTimesheet]: ...
