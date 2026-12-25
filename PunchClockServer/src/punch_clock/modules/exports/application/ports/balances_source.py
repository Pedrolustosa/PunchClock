from typing import Protocol

from punch_clock.modules.reports.application.queries.balances_query import BalancesQuery
from punch_clock.modules.reports.application.responses.balances_response import (
    BalancesResponse,
)


class BalancesSource(Protocol):
    async def handle(self, query: BalancesQuery) -> BalancesResponse: ...
