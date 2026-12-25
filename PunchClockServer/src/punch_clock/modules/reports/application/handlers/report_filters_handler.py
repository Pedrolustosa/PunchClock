from punch_clock.modules.reports.application.queries.report_filters_query import (
    ReportFiltersQuery,
)
from punch_clock.modules.reports.application.responses.report_filters_response import (
    ReportFiltersResponse,
)
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.shared.team_access import TeamAccess


class ReportFiltersHandler:
    def __init__(self, users: UserRepository, team: TeamAccess) -> None:
        self._users = users
        self._team = team

    async def handle(self, query: ReportFiltersQuery) -> ReportFiltersResponse:
        scope = await self._team.scope(query.actor)
        return ReportFiltersResponse(
            departments=await self._users.list_departments(scope.restriction())
        )
