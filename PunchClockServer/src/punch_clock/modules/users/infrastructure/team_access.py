from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.users.domain.registration_status import RegistrationStatus
from punch_clock.modules.users.infrastructure.models import UserModel
from punch_clock.shared.team_access import Actor, NotInTeamError, TeamScope

MAX_TEAM_DEPTH = 20


class SqlAlchemyTeamAccess:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def scope(self, actor: Actor) -> TeamScope:
        if actor.has_company_scope:
            return TeamScope(all_users=True)
        if not actor.is_manager:
            return TeamScope(all_users=False)
        members: set[UUID] = set()
        frontier = {actor.user_id}
        depth = 0
        while frontier and depth < MAX_TEAM_DEPTH:
            result = await self._session.execute(
                select(UserModel.id).where(
                    UserModel.manager_id.in_(frontier),
                    UserModel.registration_status == RegistrationStatus.APPROVED.value,
                )
            )
            found = set(result.scalars()) - members - {actor.user_id}
            members |= found
            frontier = found if actor.is_senior_manager else set()
            depth += 1
        return TeamScope(all_users=False, user_ids=frozenset(members))

    async def ensure_can_access(self, actor: Actor, target_user_id: UUID) -> None:
        if not (await self.scope(actor)).includes(target_user_id):
            raise NotInTeamError()
