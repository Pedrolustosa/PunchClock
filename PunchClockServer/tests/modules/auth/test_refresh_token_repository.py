from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import punch_clock.main  # noqa: F401
from punch_clock.core.database import Base
from punch_clock.modules.auth.infrastructure.refresh_token_repository import (
    SqlAlchemyRefreshTokenRepository,
)
from punch_clock.modules.roles.infrastructure.models import RoleModel
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.modules.users.infrastructure.user_repository import SqlAlchemyUserRepository
from tests.fakes import make_refresh_token, make_user


async def test_revoke_succeeds_only_once() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    user = make_user()
    async with async_sessionmaker(engine, expire_on_commit=False)() as session:
        for role in UserRole:
            session.add(RoleModel(id=uuid4(), name=role.value))
        await session.flush()
        await SqlAlchemyUserRepository(session).add(user)
        repository = SqlAlchemyRefreshTokenRepository(session)
        token = make_refresh_token(user, "current")
        await repository.add(token)
        await session.commit()
        now = datetime.now(UTC)

        first = await repository.revoke(token.id, now)
        second = await repository.revoke(token.id, now)
        await session.commit()
        stored = await repository.get_by_hash(token.token_hash)

    await engine.dispose()
    assert (first, second) == (True, False)
    assert stored is not None and stored.revoked_at is not None
