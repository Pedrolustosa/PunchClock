from math import ceil

from punch_clock.modules.users.application.employee_rules import manager_names
from punch_clock.modules.users.application.mappers import to_employee_dto
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.application.queries.list_employees_query import (
    ListEmployeesQuery,
)
from punch_clock.modules.users.application.responses.paged_employees_response import (
    PagedEmployeesResponse,
)
from punch_clock.modules.users.domain.registration_status import RegistrationStatus
from punch_clock.shared.team_access import TeamAccess


class ListEmployeesHandler:
    def __init__(self, users: UserRepository, team: TeamAccess) -> None:
        self._users = users
        self._team = team

    async def handle(self, query: ListEmployeesQuery) -> PagedEmployeesResponse:
        scope = await self._team.scope(query.actor)
        users, total = await self._users.search(
            query.search,
            query.status,
            query.page,
            query.page_size,
            manager_id=query.manager_id if query.actor.has_company_scope else None,
            user_ids=scope.restriction(),
            registration_status=query.registration_status
            if query.actor.has_company_scope
            else RegistrationStatus.APPROVED,
            include_anonymized=query.include_anonymized and query.actor.has_company_scope,
        )
        names = await manager_names(self._users, users)
        return PagedEmployeesResponse(
            items=[
                to_employee_dto(user, names.get(user.manager_id) if user.manager_id else None)
                for user in users
            ],
            page=query.page,
            page_size=query.page_size,
            total_items=total,
            total_pages=ceil(total / query.page_size),
        )
