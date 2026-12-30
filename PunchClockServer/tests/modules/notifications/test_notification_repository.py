from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import punch_clock.main  # noqa: F401
from punch_clock.core.database import Base
from punch_clock.modules.notifications.infrastructure.notification_repository import (
    SqlAlchemyNotificationRepository,
)
from punch_clock.modules.roles.infrastructure.models import RoleModel
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.modules.users.infrastructure.user_repository import SqlAlchemyUserRepository
from tests.fakes import make_user
from tests.modules.notifications.helpers import NOW, make_notification

ANA = make_user(email="ana@punchclock.dev")
BIA = make_user(email="bia@punchclock.dev")
ADMIN = make_user(email="admin@punchclock.dev", roles=(UserRole.ADMIN, UserRole.EMPLOYEE))
OLD_ADMIN = make_user(email="old@punchclock.dev", roles=(UserRole.ADMIN,), is_active=False)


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


async def test_round_trip_keeps_params_and_orders_newest_first() -> None:
    async with database(ANA, BIA) as session:
        repository = SqlAlchemyNotificationRepository(session)
        older = replace(make_notification(ANA.id, minutes_ago=9), params={"note": "Ação"})
        newer = make_notification(ANA.id, minutes_ago=1)
        await repository.add_many([older, newer, make_notification(BIA.id)])
        await session.commit()

        items, total = await repository.search(ANA.id, False, 1, 20)

        assert total == 2
        assert [item.id for item in items] == [newer.id, older.id]
        assert items[1].params == {"note": "Ação"}
        assert items[1].created_at == older.created_at
        assert await repository.count_unread(ANA.id) == 2


async def test_mark_read_is_owner_only_and_idempotent() -> None:
    async with database(ANA, BIA) as session:
        repository = SqlAlchemyNotificationRepository(session)
        notification = make_notification(ANA.id)
        await repository.add_many([notification])

        assert await repository.mark_read(notification.id, BIA.id, NOW) is False
        assert await repository.mark_read(uuid4(), ANA.id, NOW) is False
        assert await repository.mark_read(notification.id, ANA.id, NOW) is True
        later = NOW + timedelta(hours=1)
        assert await repository.mark_read(notification.id, ANA.id, later) is True
        await session.commit()

        stored = await repository.get_for_user(notification.id, ANA.id)
        assert stored is not None
        assert stored.read_at == NOW
        assert await repository.get_for_user(notification.id, BIA.id) is None


async def test_mark_all_read_counts_only_unread_of_user() -> None:
    async with database(ANA, BIA) as session:
        repository = SqlAlchemyNotificationRepository(session)
        await repository.add_many(
            [
                make_notification(ANA.id),
                make_notification(ANA.id, minutes_ago=1),
                make_notification(ANA.id, minutes_ago=2, read=True),
                make_notification(BIA.id),
            ]
        )

        assert await repository.mark_all_read(ANA.id, NOW) == 2
        assert await repository.count_unread(ANA.id) == 0
        assert await repository.count_unread(BIA.id) == 1
        items, total = await repository.search(ANA.id, True, 1, 20)
        assert (items, total) == ([], 0)


async def test_dedupe_key_is_unique_per_user() -> None:
    async with database(ANA, BIA) as session:
        repository = SqlAlchemyNotificationRepository(session)
        key = "IncompleteDay:2026-12-22"
        await repository.add_many(
            [
                replace(make_notification(ANA.id), dedupe_key=key),
                replace(make_notification(BIA.id), dedupe_key=key),
            ]
        )

        assert await repository.exists_by_dedupe_key(ANA.id, key) is True
        assert await repository.exists_by_dedupe_key(ANA.id, "Other") is False
        assert await repository.existing_dedupe_keys(ANA.id, [key, "Other"]) == {key}
        assert await repository.existing_dedupe_keys(ANA.id, []) == set()
        with pytest.raises(IntegrityError):
            await repository.add_many([replace(make_notification(ANA.id), dedupe_key=key)])


async def test_active_admin_ids_ignore_inactive_and_plain_users() -> None:
    async with database(ANA, ADMIN, OLD_ADMIN) as session:
        users = SqlAlchemyUserRepository(session)

        assert await users.get_company_approver_ids() == [ADMIN.id]
