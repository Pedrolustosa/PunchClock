from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import punch_clock.main  # noqa: F401
from punch_clock.core.database import Base
from punch_clock.modules.roles.infrastructure.models import RoleModel
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.modules.users.infrastructure.user_repository import SqlAlchemyUserRepository


@asynccontextmanager
async def sql_sessions(
    *users: User, path: Path | None = None
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    if path is None:
        engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool)
    else:
        engine = create_async_engine(f"sqlite+aiosqlite:///{path.as_posix()}")
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as session:
            for role in UserRole:
                session.add(RoleModel(id=uuid4(), name=role.value))
            await session.flush()
            for user in users:
                await SqlAlchemyUserRepository(session).add(user)
            await session.commit()
        yield factory
    finally:
        await engine.dispose()


@asynccontextmanager
async def sql_session(*users: User) -> AsyncIterator[AsyncSession]:
    async with sql_sessions(*users) as factory, factory() as session:
        yield session
