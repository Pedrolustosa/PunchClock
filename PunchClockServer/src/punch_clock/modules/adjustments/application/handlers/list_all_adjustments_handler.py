from math import ceil

from punch_clock.modules.adjustments.application.mappers import to_admin_adjustment_dtos
from punch_clock.modules.adjustments.application.ports.adjustment_repository import (
    AdjustmentRepository,
)
from punch_clock.modules.adjustments.application.queries.list_all_adjustments_query import (
    ListAllAdjustmentsQuery,
)
from punch_clock.modules.adjustments.application.responses.paged_admin_adjustments_response import (
    PagedAdminAdjustmentsResponse,
)
from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.shared.team_access import TeamAccess


class ListAllAdjustmentsHandler:
    def __init__(
        self,
        adjustments: AdjustmentRepository,
        punches: PunchRepository,
        users: UserRepository,
        team: TeamAccess,
    ) -> None:
        self._team = team
        self._adjustments = adjustments
        self._punches = punches
        self._users = users

    async def handle(self, query: ListAllAdjustmentsQuery) -> PagedAdminAdjustmentsResponse:
        scope = await self._team.scope(query.actor)
        requests, total = await self._adjustments.search_all(
            query.status, query.search, query.page, query.page_size, scope.restriction()
        )
        return PagedAdminAdjustmentsResponse(
            items=await to_admin_adjustment_dtos(requests, self._punches, self._users),
            page=query.page,
            page_size=query.page_size,
            total_items=total,
            total_pages=ceil(total / query.page_size),
        )
