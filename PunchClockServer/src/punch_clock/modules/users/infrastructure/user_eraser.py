import secrets
from datetime import UTC
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.auth.application.ports.password_hasher import PasswordHasher
from punch_clock.modules.users.domain.anonymization import anonymized_email
from punch_clock.modules.users.infrastructure.models import UserModel
from punch_clock.shared.clock import Clock
from punch_clock.shared.personal_data import ErasureReport

TABLE = "users"

DISCARDED_SECRET_BYTES = 48


class SqlAlchemyUserEraser:
    def __init__(self, session: AsyncSession, hasher: PasswordHasher, clock: Clock) -> None:
        self._session = session
        self._hasher = hasher
        self._clock = clock

    async def erase(self, user_id: UUID, anonymized_name: str) -> ErasureReport:
        model = await self._session.get(UserModel, user_id)
        if model is None:
            return ErasureReport(TABLE, 0)
        model.full_name = anonymized_name
        model.email = anonymized_email(user_id)
        model.phone_number = None
        model.registration_number = None
        model.job_title = None
        model.password_hash = await self._hasher.hash(secrets.token_urlsafe(DISCARDED_SECRET_BYTES))
        model.session_version = model.session_version + 1
        model.anonymized_at = self._clock.now().astimezone(UTC)
        await self._session.flush()
        return ErasureReport(TABLE, 1)
