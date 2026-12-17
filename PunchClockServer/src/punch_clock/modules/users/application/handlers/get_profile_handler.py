from punch_clock.modules.users.application.dtos.user_dto import UserDto
from punch_clock.modules.users.application.mappers import to_user_dto
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.application.queries.get_profile_query import GetProfileQuery
from punch_clock.modules.users.domain.exceptions import UserNotFoundError


class GetProfileHandler:
    def __init__(self, users: UserRepository) -> None:
        self._users = users

    async def handle(self, query: GetProfileQuery) -> UserDto:
        user = await self._users.get_by_id(query.user_id)
        if user is None:
            raise UserNotFoundError()
        return to_user_dto(user)
