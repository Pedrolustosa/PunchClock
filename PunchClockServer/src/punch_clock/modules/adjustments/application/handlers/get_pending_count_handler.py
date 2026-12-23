from punch_clock.modules.adjustments.application.dtos.pending_count_dto import PendingCountDto
from punch_clock.modules.adjustments.application.ports.adjustment_repository import (
    AdjustmentRepository,
)
from punch_clock.modules.adjustments.application.queries.get_pending_count_query import (
    GetPendingCountQuery,
)


class GetPendingCountHandler:
    def __init__(self, adjustments: AdjustmentRepository) -> None:
        self._adjustments = adjustments

    async def handle(self, query: GetPendingCountQuery) -> PendingCountDto:
        return PendingCountDto(count=await self._adjustments.count_pending())
