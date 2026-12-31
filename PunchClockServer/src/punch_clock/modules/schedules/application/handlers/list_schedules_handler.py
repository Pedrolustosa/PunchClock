from collections import defaultdict
from datetime import UTC, tzinfo
from uuid import UUID

from punch_clock.modules.schedules.application.dtos.employee_schedule_dto import (
    EmployeeScheduleDto,
)
from punch_clock.modules.schedules.application.mappers import to_current_schedule_dto
from punch_clock.modules.schedules.application.ports.schedule_repository import (
    ScheduleRepository,
)
from punch_clock.modules.schedules.application.queries.list_schedules_query import (
    ListSchedulesQuery,
)
from punch_clock.modules.schedules.application.responses.employee_schedules_response import (
    EmployeeSchedulesResponse,
)
from punch_clock.modules.schedules.domain.work_schedule import WorkSchedule
from punch_clock.modules.users.application.mappers import to_user_dto
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.shared.clock import Clock, SystemClock


class ListSchedulesHandler:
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

    async def handle(self, query: ListSchedulesQuery) -> EmployeeSchedulesResponse:
        today = self._clock.now().astimezone(self._time_zone).date()
        users = sorted(await self._users.list_active(), key=lambda user: user.full_name.casefold())
        versions: defaultdict[UUID, list[WorkSchedule]] = defaultdict(list)
        for version in await self._schedules.list_versions_for_users([user.id for user in users]):
            versions[version.user_id].append(version)
        items = [
            EmployeeScheduleDto(
                user=to_user_dto(user),
                schedule=to_current_schedule_dto(user.id, versions[user.id], today),
            )
            for user in users
        ]
        return EmployeeSchedulesResponse(items=items)
