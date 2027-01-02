from uuid import UUID

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.auth.application.handlers.login_handler import email_key
from punch_clock.modules.auth.infrastructure.models import AuthAttemptModel
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.shared.personal_data import ErasureReport

TABLE = "auth_attempts"


class SqlAlchemyAuthAttemptEraser:
    def __init__(self, session: AsyncSession, users: UserRepository) -> None:
        self._session = session
        self._users = users

    async def erase(self, user_id: UUID, anonymized_name: str) -> ErasureReport:
        user = await self._users.get_by_id(user_id)
        if user is None:
            return ErasureReport(TABLE, 0)
        result = await self._session.execute(
            delete(AuthAttemptModel)
            .where(AuthAttemptModel.key == email_key(user.email))
            .execution_options(synchronize_session=False)
        )
        return ErasureReport(TABLE, result.rowcount or 0)
