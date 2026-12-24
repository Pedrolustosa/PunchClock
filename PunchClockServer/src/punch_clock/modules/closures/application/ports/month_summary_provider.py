from typing import Protocol
from uuid import UUID

from punch_clock.modules.timesheets.application.month_period import MonthPeriod
from punch_clock.modules.timesheets.application.month_summary import MonthSummary


class MonthSummaryProvider(Protocol):
    async def month_summary(self, user_id: UUID, period: MonthPeriod) -> MonthSummary: ...
