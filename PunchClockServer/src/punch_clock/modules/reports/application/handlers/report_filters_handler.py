from punch_clock.modules.reports.application.queries.report_filters_query import (
    ReportFiltersQuery,
)
from punch_clock.modules.reports.application.responses.report_filters_response import (
    ReportFiltersResponse,
)
from punch_clock.modules.users.application.ports.user_repository import UserRepository


class ReportFiltersHandler:
    def __init__(self, users: UserRepository) -> None:
        self._users = users

    async def handle(self, query: ReportFiltersQuery) -> ReportFiltersResponse:
        return ReportFiltersResponse(departments=await self._users.list_departments())
