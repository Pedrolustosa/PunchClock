from punch_clock.modules.absences.application.mappers import to_paged_absences
from punch_clock.modules.absences.application.ports.absence_repository import (
    AbsenceRepository,
)
from punch_clock.modules.absences.application.queries.list_absences_query import (
    ListAbsencesQuery,
)
from punch_clock.modules.absences.application.responses.paged_absences_response import (
    PagedAbsencesResponse,
)
from punch_clock.modules.users.application.ports.user_repository import UserRepository


class ListAbsencesHandler:
    def __init__(self, absences: AbsenceRepository, users: UserRepository) -> None:
        self._absences = absences
        self._users = users

    async def handle(self, query: ListAbsencesQuery) -> PagedAbsencesResponse:
        absences, total = await self._absences.search(
            query.user_id,
            query.kind,
            query.date_from,
            query.date_to,
            query.search,
            query.page,
            query.page_size,
        )
        return await to_paged_absences(absences, total, query.page, query.page_size, self._users)
