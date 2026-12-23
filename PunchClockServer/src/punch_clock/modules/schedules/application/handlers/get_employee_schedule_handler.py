from punch_clock.modules.schedules.application.dtos.employee_schedule_dto import (
    EmployeeScheduleDto,
)
from punch_clock.modules.schedules.application.mappers import to_schedule_dto
from punch_clock.modules.schedules.application.ports.schedule_repository import (
    ScheduleRepository,
)
from punch_clock.modules.schedules.application.queries.get_employee_schedule_query import (
    GetEmployeeScheduleQuery,
)
from punch_clock.modules.schedules.domain.default_schedule import default_schedule
from punch_clock.modules.users.application.mappers import to_user_dto
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import UserNotFoundError


class GetEmployeeScheduleHandler:
    def __init__(self, users: UserRepository, schedules: ScheduleRepository) -> None:
        self._users = users
        self._schedules = schedules

    async def handle(self, query: GetEmployeeScheduleQuery) -> EmployeeScheduleDto:
        user = await self._users.get_by_id(query.user_id)
        if user is None:
            raise UserNotFoundError()
        saved = await self._schedules.get_by_user_id(user.id)
        schedule = (
            to_schedule_dto(saved, is_default=False)
            if saved is not None
            else to_schedule_dto(default_schedule(user.id), is_default=True)
        )
        return EmployeeScheduleDto(user=to_user_dto(user), schedule=schedule)
