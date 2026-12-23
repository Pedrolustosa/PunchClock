from math import ceil

from punch_clock.modules.adjustments.application.mappers import to_adjustment_dtos
from punch_clock.modules.adjustments.application.ports.adjustment_repository import (
    AdjustmentRepository,
)
from punch_clock.modules.adjustments.application.queries.list_my_adjustments_query import (
    ListMyAdjustmentsQuery,
)
from punch_clock.modules.adjustments.application.responses.paged_adjustments_response import (
    PagedAdjustmentsResponse,
)
from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository
from punch_clock.modules.users.application.ports.user_repository import UserRepository


class ListMyAdjustmentsHandler:
    def __init__(
        self,
        adjustments: AdjustmentRepository,
        punches: PunchRepository,
        users: UserRepository | None = None,
    ) -> None:
        self._adjustments = adjustments
        self._punches = punches
        self._users = users

    async def handle(self, query: ListMyAdjustmentsQuery) -> PagedAdjustmentsResponse:
        requests, total = await self._adjustments.search_by_user(
            query.user_id, query.status, query.page, query.page_size
        )
        return PagedAdjustmentsResponse(
            items=await to_adjustment_dtos(requests, self._punches, self._users),
            page=query.page,
            page_size=query.page_size,
            total_items=total,
            total_pages=ceil(total / query.page_size),
        )
