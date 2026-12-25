from collections.abc import Sequence

from punch_clock.modules.adjustments.application.dtos.adjustment_detail_dto import (
    AdjustmentDetailDto,
    DayPunchDto,
)
from punch_clock.modules.adjustments.application.dtos.admin_adjustment_dto import (
    AdminAdjustmentDto,
)
from punch_clock.modules.adjustments.application.mappers import to_admin_adjustment_dtos
from punch_clock.modules.adjustments.application.ports.adjustment_repository import (
    AdjustmentRepository,
)
from punch_clock.modules.adjustments.application.queries.get_adjustment_detail_query import (
    GetAdjustmentDetailQuery,
)
from punch_clock.modules.adjustments.domain.adjustment_request import AdjustmentRequest
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.adjustments.domain.check_adjustment import check_adjustment
from punch_clock.modules.adjustments.domain.exceptions import (
    AdjustmentNotFoundError,
    InvalidAdjustmentError,
)
from punch_clock.modules.adjustments.domain.punch_snapshot import PunchSnapshot
from punch_clock.modules.punches.application.day_validation import PUNCH_ORDER
from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.shared.team_access import TeamAccess


def to_day_punch_dtos(punches: Sequence[PunchSnapshot]) -> list[DayPunchDto]:
    ordered = sorted(punches, key=lambda punch: PUNCH_ORDER.index(punch.type))
    return [DayPunchDto(type=punch.type, punched_at=punch.punched_at) for punch in ordered]


class GetAdjustmentDetailHandler:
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

    async def handle(self, query: GetAdjustmentDetailQuery) -> AdjustmentDetailDto:
        request = await self._adjustments.get_by_id(query.adjustment_id)
        if request is None:
            raise AdjustmentNotFoundError()
        await self._team.ensure_can_access(query.actor, request.user_id)
        base = (await to_admin_adjustment_dtos([request], self._punches, self._users))[0]
        if request.status != AdjustmentStatus.PENDING:
            return AdjustmentDetailDto(
                **dict(base),
                day_before=None,
                day_after=None,
                is_applicable=False,
                invalid_reason=None,
            )
        return await self._simulate(request, base)

    async def _simulate(
        self, request: AdjustmentRequest, base: AdminAdjustmentDto
    ) -> AdjustmentDetailDto:
        day = await self._punches.list_by_user_and_date(request.user_id, request.work_date)
        before = [PunchSnapshot(punch.type, punch.punched_at, punch.id) for punch in day]
        try:
            after = check_adjustment(before, request)
        except InvalidAdjustmentError as error:
            return AdjustmentDetailDto(
                **dict(base),
                day_before=to_day_punch_dtos(before),
                day_after=None,
                is_applicable=False,
                invalid_reason=error.message,
            )
        return AdjustmentDetailDto(
            **dict(base),
            day_before=to_day_punch_dtos(before),
            day_after=to_day_punch_dtos(after),
            is_applicable=True,
            invalid_reason=None,
        )
