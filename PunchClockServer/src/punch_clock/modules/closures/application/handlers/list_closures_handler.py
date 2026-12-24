from punch_clock.modules.closures.application.mappers import to_closure_dto
from punch_clock.modules.closures.application.ports.closure_repository import (
    ClosureRepository,
)
from punch_clock.modules.closures.application.queries.list_closures_query import (
    ListClosuresQuery,
)
from punch_clock.modules.closures.application.responses.closures_response import (
    ClosuresResponse,
)
from punch_clock.modules.users.application.ports.user_repository import UserRepository


class ListClosuresHandler:
    def __init__(self, closures: ClosureRepository, users: UserRepository) -> None:
        self._closures = closures
        self._users = users

    async def handle(self, query: ListClosuresQuery) -> ClosuresResponse:
        closures = await self._closures.list_all()
        if not closures:
            return ClosuresResponse(items=[])
        counts = await self._closures.count_snapshots([closure.id for closure in closures])
        names = {
            user.id: user.full_name
            for user in await self._users.list_by_ids({closure.closed_by for closure in closures})
        }
        return ClosuresResponse(
            items=[
                to_closure_dto(closure, names, counts.get(closure.id, 0)) for closure in closures
            ]
        )
