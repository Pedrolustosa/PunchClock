from punch_clock.modules.users.application.dtos.employee_dto import EmployeeDto
from punch_clock.modules.users.application.mappers import to_employee_dto
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.application.queries.get_employee_query import GetEmployeeQuery
from punch_clock.modules.users.domain.exceptions import UserNotFoundError


class GetEmployeeHandler:
    def __init__(self, users: UserRepository) -> None:
        self._users = users

    async def handle(self, query: GetEmployeeQuery) -> EmployeeDto:
        user = await self._users.get_by_id(query.employee_id)
        if user is None:
            raise UserNotFoundError()
        return to_employee_dto(user)
