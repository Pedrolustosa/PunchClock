from punch_clock.modules.users.application.dtos.employee_dto import EmployeeDto
from punch_clock.modules.users.application.employee_rules import manager_name_of
from punch_clock.modules.users.application.mappers import to_employee_dto
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.application.queries.get_employee_query import GetEmployeeQuery
from punch_clock.modules.users.domain.exceptions import UserNotFoundError
from punch_clock.shared.team_access import TeamAccess


class GetEmployeeHandler:
    def __init__(self, users: UserRepository, team: TeamAccess) -> None:
        self._users = users
        self._team = team

    async def handle(self, query: GetEmployeeQuery) -> EmployeeDto:
        await self._team.ensure_can_access(query.actor, query.employee_id)
        user = await self._users.get_by_id(query.employee_id)
        if user is None:
            raise UserNotFoundError()
        return to_employee_dto(user, await manager_name_of(self._users, user))
