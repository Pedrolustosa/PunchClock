from datetime import UTC, tzinfo

from punch_clock.modules.schedules.application.dtos.employee_schedule_dto import (
    EmployeeScheduleDto,
)
from punch_clock.modules.schedules.application.mappers import to_current_schedule_dto
from punch_clock.modules.schedules.application.ports.schedule_repository import (
    ScheduleRepository,
)
from punch_clock.modules.schedules.application.queries.get_employee_schedule_query import (
    GetEmployeeScheduleQuery,
)
from punch_clock.modules.users.application.mappers import to_user_dto
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import UserNotFoundError
from punch_clock.shared.clock import Clock, SystemClock


class GetEmployeeScheduleHandler:
    def __init__(
        self,
        users: UserRepository,
        schedules: ScheduleRepository,
        *,
        clock: Clock | None = None,
        time_zone: tzinfo = UTC,
    ) -> None:
        self._users = users
        self._schedules = schedules
        self._clock = clock or SystemClock()
        self._time_zone = time_zone

    async def handle(self, query: GetEmployeeScheduleQuery) -> EmployeeScheduleDto:
        user = await self._users.get_by_id(query.user_id)
        if user is None:
            raise UserNotFoundError()
        today = self._clock.now().astimezone(self._time_zone).date()
        versions = await self._schedules.list_versions(user.id)
        return EmployeeScheduleDto(
            user=to_user_dto(user), schedule=to_current_schedule_dto(user.id, versions, today)
        )
