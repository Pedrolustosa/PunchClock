from punch_clock.modules.closures.application.mappers import (
    to_closure_dto,
    to_employee_snapshot_dto,
)
from punch_clock.modules.closures.application.ports.closure_repository import (
    ClosureRepository,
)
from punch_clock.modules.closures.application.queries.get_closure_query import GetClosureQuery
from punch_clock.modules.closures.application.responses.closure_detail_response import (
    ClosureDetailResponse,
)
from punch_clock.modules.closures.domain.exceptions import ClosureNotFoundError
from punch_clock.modules.users.application.ports.user_repository import UserRepository


class GetClosureHandler:
    def __init__(self, closures: ClosureRepository, users: UserRepository) -> None:
        self._closures = closures
        self._users = users

    async def handle(self, query: GetClosureQuery) -> ClosureDetailResponse:
        closure = await self._closures.get_by_month(query.month)
        if closure is None:
            raise ClosureNotFoundError()

        snapshots = await self._closures.list_snapshots(closure.id)
        people = {
            user.id: user
            for user in await self._users.list_by_ids(
                {closure.closed_by, *(snapshot.user_id for snapshot in snapshots)}
            )
        }
        employees = sorted(
            (snapshot for snapshot in snapshots if snapshot.user_id in people),
            key=lambda snapshot: (
                people[snapshot.user_id].full_name.casefold(),
                str(snapshot.user_id),
            ),
        )
        names = {user_id: user.full_name for user_id, user in people.items()}
        return ClosureDetailResponse(
            closure=to_closure_dto(closure, names, len(snapshots)),
            employees=[
                to_employee_snapshot_dto(people[snapshot.user_id], snapshot)
                for snapshot in employees
            ],
        )
