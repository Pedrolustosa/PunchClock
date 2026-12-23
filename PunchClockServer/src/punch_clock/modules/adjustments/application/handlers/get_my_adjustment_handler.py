from punch_clock.modules.adjustments.application.dtos.adjustment_dto import AdjustmentDto
from punch_clock.modules.adjustments.application.mappers import to_adjustment_dtos
from punch_clock.modules.adjustments.application.ports.adjustment_repository import (
    AdjustmentRepository,
)
from punch_clock.modules.adjustments.application.queries.get_my_adjustment_query import (
    GetMyAdjustmentQuery,
)
from punch_clock.modules.adjustments.domain.exceptions import AdjustmentNotFoundError
from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository
from punch_clock.modules.users.application.ports.user_repository import UserRepository


class GetMyAdjustmentHandler:
    def __init__(
        self,
        adjustments: AdjustmentRepository,
        punches: PunchRepository,
        users: UserRepository | None = None,
    ) -> None:
        self._adjustments = adjustments
        self._punches = punches
        self._users = users

    async def handle(self, query: GetMyAdjustmentQuery) -> AdjustmentDto:
        request = await self._adjustments.get_by_id_for_user(query.adjustment_id, query.user_id)
        if request is None:
            raise AdjustmentNotFoundError()
        return (await to_adjustment_dtos([request], self._punches, self._users))[0]
