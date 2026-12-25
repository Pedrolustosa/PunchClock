from punch_clock.modules.adjustments.application.dtos.pending_count_dto import PendingCountDto
from punch_clock.modules.adjustments.application.pending_counter import count_pending_in_scope
from punch_clock.modules.adjustments.application.ports.adjustment_repository import (
    AdjustmentRepository,
)
from punch_clock.modules.adjustments.application.queries.get_pending_count_query import (
    GetPendingCountQuery,
)
from punch_clock.shared.team_access import TeamAccess


class GetPendingCountHandler:
    def __init__(self, adjustments: AdjustmentRepository, team: TeamAccess) -> None:
        self._adjustments = adjustments
        self._team = team

    async def handle(self, query: GetPendingCountQuery) -> PendingCountDto:
        scope = await self._team.scope(query.actor)
        return PendingCountDto(count=await count_pending_in_scope(self._adjustments, scope))
