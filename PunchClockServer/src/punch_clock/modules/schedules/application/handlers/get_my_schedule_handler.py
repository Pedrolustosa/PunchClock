from punch_clock.modules.schedules.application.dtos.schedule_dto import ScheduleDto
from punch_clock.modules.schedules.application.mappers import to_schedule_dto
from punch_clock.modules.schedules.application.ports.schedule_repository import (
    ScheduleRepository,
)
from punch_clock.modules.schedules.application.queries.get_my_schedule_query import (
    GetMyScheduleQuery,
)
from punch_clock.modules.schedules.domain.default_schedule import default_schedule


class GetMyScheduleHandler:
    def __init__(self, schedules: ScheduleRepository) -> None:
        self._schedules = schedules

    async def handle(self, query: GetMyScheduleQuery) -> ScheduleDto:
        saved = await self._schedules.get_by_user_id(query.user_id)
        if saved is None:
            return to_schedule_dto(default_schedule(query.user_id), is_default=True)
        return to_schedule_dto(saved, is_default=False)
