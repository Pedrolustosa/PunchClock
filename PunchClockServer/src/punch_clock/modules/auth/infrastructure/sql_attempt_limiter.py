import math
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from punch_clock.modules.auth.infrastructure.models import AuthAttemptModel
from punch_clock.shared.clock import Clock


class SqlAlchemyAttemptLimiter:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        max_attempts: int,
        window: timedelta,
        clock: Clock,
    ) -> None:
        self._sessions = sessions
        self._max_attempts = max_attempts
        self._window = window
        self._clock = clock

    async def retry_after(self, key: str) -> int | None:
        now = self._clock.now()
        async with self._sessions() as session:
            recent = await session.scalars(
                select(AuthAttemptModel.attempted_at)
                .where(
                    AuthAttemptModel.key == key, AuthAttemptModel.attempted_at > now - self._window
                )
                .order_by(AuthAttemptModel.attempted_at.desc())
                .limit(self._max_attempts)
            )
            attempts = list(recent)
        if len(attempts) < self._max_attempts:
            return None
        remaining = attempts[-1] + self._window - now
        return max(1, math.ceil(remaining.total_seconds()))

    async def record(self, key: str) -> None:
        now = self._clock.now()
        async with self._sessions() as session, session.begin():
            await session.execute(
                delete(AuthAttemptModel).where(
                    AuthAttemptModel.key == key, AuthAttemptModel.attempted_at <= now - self._window
                )
            )
            session.add(AuthAttemptModel(id=uuid4(), key=key, attempted_at=now))

    async def reset(self, key: str) -> None:
        async with self._sessions() as session, session.begin():
            await session.execute(delete(AuthAttemptModel).where(AuthAttemptModel.key == key))
