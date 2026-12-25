from punch_clock.modules.users.application.dtos.manager_dto import ManagerDto
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.application.queries.list_managers_query import ListManagersQuery
from punch_clock.modules.users.application.responses.managers_response import ManagersResponse


class ListManagersHandler:
    def __init__(self, users: UserRepository) -> None:
        self._users = users

    async def handle(self, query: ListManagersQuery) -> ManagersResponse:
        return ManagersResponse(
            items=[
                ManagerDto(id=user.id, full_name=user.full_name, email=user.email)
                for user in await self._users.list_managers()
            ]
        )
