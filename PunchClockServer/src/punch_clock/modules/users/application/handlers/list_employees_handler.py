from math import ceil

from punch_clock.modules.users.application.mappers import to_employee_dto
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.application.queries.list_employees_query import (
    ListEmployeesQuery,
)
from punch_clock.modules.users.application.responses.paged_employees_response import (
    PagedEmployeesResponse,
)


class ListEmployeesHandler:
    def __init__(self, users: UserRepository) -> None:
        self._users = users

    async def handle(self, query: ListEmployeesQuery) -> PagedEmployeesResponse:
        users, total = await self._users.search(
            query.search, query.status, query.page, query.page_size
        )
        return PagedEmployeesResponse(
            items=[to_employee_dto(user) for user in users],
            page=query.page,
            page_size=query.page_size,
            total_items=total,
            total_pages=ceil(total / query.page_size),
        )
