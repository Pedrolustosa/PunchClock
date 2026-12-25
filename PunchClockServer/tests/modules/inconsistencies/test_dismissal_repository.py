from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import date
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import punch_clock.main  # noqa: F401
from punch_clock.core.database import Base
from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode
from punch_clock.modules.inconsistencies.infrastructure.dismissal_repository import (
    SqlAlchemyDismissalRepository,
)
from punch_clock.modules.roles.infrastructure.models import RoleModel
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.modules.users.infrastructure.user_repository import SqlAlchemyUserRepository
from tests.fakes import make_user
from tests.modules.inconsistencies.helpers import YESTERDAY, make_dismissal

ANA = make_user(email="ana@punchclock.dev")
BIA = make_user(email="bia@punchclock.dev")
UNUSUAL = InconsistencyCode.UNUSUAL_HOUR


@asynccontextmanager
async def database(*users: User) -> AsyncIterator[AsyncSession]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        for role in UserRole:
            session.add(RoleModel(id=uuid4(), name=role.value))
        await session.flush()
        repository = SqlAlchemyUserRepository(session)
        for user in users:
            await repository.add(user)
        await session.commit()
        yield session
    await engine.dispose()


async def test_round_trip_list_and_remove() -> None:
    async with database(ANA, BIA) as session:
        repository = SqlAlchemyDismissalRepository(session)
        kept = make_dismissal(ANA.id, YESTERDAY, UNUSUAL, "Plantão")
        await repository.add(kept)
        await repository.add(make_dismissal(ANA.id, date(2026, 12, 1), UNUSUAL))
        await repository.add(make_dismissal(BIA.id, YESTERDAY, UNUSUAL))
        await session.commit()

        loaded = await repository.get(ANA.id, YESTERDAY, UNUSUAL)
        listed = await repository.list_for([ANA.id], date(2026, 12, 18), YESTERDAY)

        assert loaded == kept
        assert listed == [kept]
        await repository.remove(kept)
        await session.commit()
        assert await repository.get(ANA.id, YESTERDAY, UNUSUAL) is None


async def test_same_key_is_unique() -> None:
    async with database(ANA) as session:
        repository = SqlAlchemyDismissalRepository(session)
        first = make_dismissal(ANA.id, YESTERDAY, UNUSUAL)
        await repository.add(first)

        with pytest.raises(IntegrityError):
            await repository.add(replace(first, id=uuid4()))


async def test_list_for_no_users_is_empty() -> None:
    async with database() as session:
        assert await SqlAlchemyDismissalRepository(session).list_for([], YESTERDAY, YESTERDAY) == []
