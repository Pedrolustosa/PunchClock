from punch_clock.modules.schedules.application.dtos.employee_schedule_dto import (
    EmployeeScheduleDto,
)
from punch_clock.modules.schedules.application.mappers import to_schedule_dto
from punch_clock.modules.schedules.application.ports.schedule_repository import (
    ScheduleRepository,
)
from punch_clock.modules.schedules.application.queries.list_schedules_query import (
    ListSchedulesQuery,
)
from punch_clock.modules.schedules.application.responses.employee_schedules_response import (
    EmployeeSchedulesResponse,
)
from punch_clock.modules.schedules.domain.default_schedule import default_schedule
from punch_clock.modules.users.application.mappers import to_user_dto
from punch_clock.modules.users.application.ports.user_repository import UserRepository


class ListSchedulesHandler:
    def __init__(self, users: UserRepository, schedules: ScheduleRepository) -> None:
        self._users = users
        self._schedules = schedules

    async def handle(self, query: ListSchedulesQuery) -> EmployeeSchedulesResponse:
        users = sorted(await self._users.list_active(), key=lambda user: user.full_name.casefold())
        saved = {schedule.user_id: schedule for schedule in await self._schedules.list_all()}
        items = [
            EmployeeScheduleDto(
                user=to_user_dto(user),
                schedule=(
                    to_schedule_dto(saved[user.id], is_default=False)
                    if user.id in saved
                    else to_schedule_dto(default_schedule(user.id), is_default=True)
                ),
            )
            for user in users
        ]
        return EmployeeSchedulesResponse(items=items)
