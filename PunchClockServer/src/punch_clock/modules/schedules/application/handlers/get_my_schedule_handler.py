from datetime import UTC, tzinfo

from punch_clock.modules.schedules.application.dtos.schedule_dto import ScheduleDto
from punch_clock.modules.schedules.application.mappers import to_current_schedule_dto
from punch_clock.modules.schedules.application.ports.schedule_repository import (
    ScheduleRepository,
)
from punch_clock.modules.schedules.application.queries.get_my_schedule_query import (
    GetMyScheduleQuery,
)
from punch_clock.shared.clock import Clock, SystemClock


class GetMyScheduleHandler:
    def __init__(
        self,
        schedules: ScheduleRepository,
        *,
        clock: Clock | None = None,
        time_zone: tzinfo = UTC,
    ) -> None:
        self._schedules = schedules
        self._clock = clock or SystemClock()
        self._time_zone = time_zone

    async def handle(self, query: GetMyScheduleQuery) -> ScheduleDto:
        today = self._clock.now().astimezone(self._time_zone).date()
        versions = await self._schedules.list_versions(query.user_id)
        return to_current_schedule_dto(query.user_id, versions, today)
