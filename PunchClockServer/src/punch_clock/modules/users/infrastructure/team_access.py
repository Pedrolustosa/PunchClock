from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.users.infrastructure.models import UserModel
from punch_clock.shared.team_access import Actor, NotInTeamError, TeamScope


class SqlAlchemyTeamAccess:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def scope(self, actor: Actor) -> TeamScope:
        if actor.is_admin:
            return TeamScope(all_users=True)
        if not actor.is_manager:
            return TeamScope(all_users=False)
        result = await self._session.execute(
            select(UserModel.id).where(
                UserModel.manager_id == actor.user_id, UserModel.id != actor.user_id
            )
        )
        return TeamScope(all_users=False, user_ids=frozenset(result.scalars()))

    async def ensure_can_access(self, actor: Actor, target_user_id: UUID) -> None:
        if not (await self.scope(actor)).includes(target_user_id):
            raise NotInTeamError()
