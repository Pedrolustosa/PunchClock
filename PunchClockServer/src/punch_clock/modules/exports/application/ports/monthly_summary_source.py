from typing import Protocol

from punch_clock.modules.reports.application.queries.monthly_summary_query import (
    MonthlySummaryQuery,
)
from punch_clock.modules.reports.application.responses.monthly_summary_response import (
    MonthlySummaryResponse,
)


class MonthlySummarySource(Protocol):
    async def handle(self, query: MonthlySummaryQuery) -> MonthlySummaryResponse: ...
