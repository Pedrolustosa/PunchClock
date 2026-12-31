from punch_clock.modules.schedules.application.mappers import to_schedule_version_dto
from punch_clock.modules.schedules.application.ports.schedule_repository import (
    ScheduleRepository,
)
from punch_clock.modules.schedules.application.queries.get_schedule_history_query import (
    GetScheduleHistoryQuery,
)
from punch_clock.modules.schedules.application.responses.schedule_history_response import (
    ScheduleHistoryResponse,
)
from punch_clock.modules.schedules.domain.schedule_history import newest_first
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import UserNotFoundError


class GetScheduleHistoryHandler:
    def __init__(self, users: UserRepository, schedules: ScheduleRepository) -> None:
        self._users = users
        self._schedules = schedules

    async def handle(self, query: GetScheduleHistoryQuery) -> ScheduleHistoryResponse:
        if await self._users.get_by_id(query.user_id) is None:
            raise UserNotFoundError()
        versions = await self._schedules.list_versions(query.user_id)
        return ScheduleHistoryResponse(
            items=[to_schedule_version_dto(version) for version in newest_first(versions)]
        )
