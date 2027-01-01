from zoneinfo import ZoneInfo

from punch_clock.modules.users.application.dtos.profile_dto import ProfileDto
from punch_clock.modules.users.application.mappers import to_profile_dto
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.application.queries.get_profile_query import GetProfileQuery
from punch_clock.modules.users.domain.exceptions import UserNotFoundError


class GetProfileHandler:
    def __init__(self, users: UserRepository, time_zone: ZoneInfo) -> None:
        self._users = users
        self._time_zone = time_zone

    async def handle(self, query: GetProfileQuery) -> ProfileDto:
        user = await self._users.get_by_id(query.user_id)
        if user is None:
            raise UserNotFoundError()
        return to_profile_dto(user, self._time_zone)
