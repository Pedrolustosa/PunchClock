from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import UTC, date, datetime, time
from uuid import uuid4

import pytest
from sqlalchemy import event, func, select
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

import punch_clock.main
from punch_clock.core.database import Base
from punch_clock.modules.closures.domain.closure import MonthClosure
from punch_clock.modules.closures.domain.month_snapshot import MonthSnapshot, SnapshotScheduleChange
from punch_clock.modules.closures.infrastructure.closed_month_reader import ClosedMonthReaderImpl
from punch_clock.modules.closures.infrastructure.closure_repository import (
    SqlAlchemyClosureRepository,
)
from punch_clock.modules.closures.infrastructure.models import MonthSnapshotScheduleModel
from punch_clock.modules.roles.infrastructure.models import RoleModel
from punch_clock.modules.schedules.application.schedule_provider import ScheduleProvider
from punch_clock.modules.schedules.domain.default_schedule import default_schedule
from punch_clock.modules.schedules.domain.work_schedule import EPOCH, WorkSchedule
from punch_clock.modules.schedules.infrastructure.schedule_repository import (
    SqlAlchemyScheduleRepository,
)
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.modules.users.infrastructure.user_repository import SqlAlchemyUserRepository
from tests.fakes import make_user
from tests.modules.closures.helpers import WEEKDAYS

APPLICATION = punch_clock.main.app
NOW = datetime(2026, 12, 24, 15, 0, tzinfo=UTC)


def version(user: User, effective_from: date, end: time = time(17, 0)) -> WorkSchedule:
    return WorkSchedule(
        user_id=user.id,
        start_time=time(8, 0),
        end_time=end,
        lunch_minutes=60,
        tolerance_minutes=10,
        work_days=WEEKDAYS,
        updated_at=NOW,
        effective_from=effective_from,
    )


@pytest.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    created = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with created.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    yield created
    await created.dispose()


@pytest.fixture
async def session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    async with async_sessionmaker(engine, expire_on_commit=False)() as opened:
        yield opened


async def seed(session: AsyncSession, count: int) -> list[User]:
    for role in UserRole:
        session.add(RoleModel(id=uuid4(), name=role.value))
    await session.flush()
    users = [make_user(email=f"user{index}@punchclock.dev") for index in range(count)]
    for user in users:
        await SqlAlchemyUserRepository(session).add(user)
    await session.commit()
    return users


async def test_versions_are_keyed_by_user_and_date(session: AsyncSession) -> None:
    [ana] = await seed(session, 1)
    repository = SqlAlchemyScheduleRepository(session)

    assert await repository.ensure_base_version(ana.id, NOW) is True
    assert await repository.ensure_base_version(ana.id, NOW) is False
    await repository.upsert_version(version(ana, date(2026, 12, 1), end=time(15, 0)))
    await repository.upsert_version(version(ana, date(2026, 12, 1), end=time(16, 0)))
    await session.commit()

    stored = await repository.list_versions(ana.id)
    assert [(item.effective_from, item.end_time) for item in stored] == [
        (EPOCH, time(17, 0)),
        (date(2026, 12, 1), time(16, 0)),
    ]
    assert stored[0] == replace(default_schedule(ana.id), updated_at=stored[0].updated_at)
    assert await repository.get_version(ana.id, date(2026, 12, 1)) == stored[1]
    assert await repository.get_version(ana.id, date(2026, 12, 2)) is None


async def test_range_loading_is_one_query_for_any_team_size(
    engine: AsyncEngine, session: AsyncSession
) -> None:
    users = await seed(session, 5)
    repository = SqlAlchemyScheduleRepository(session)
    for user in users:
        await repository.upsert_version(version(user, EPOCH))
        await repository.upsert_version(version(user, date(2026, 11, 16), end=time(15, 0)))
    await session.commit()
    statements: list[str] = []

    def record(*args: object) -> None:
        statements.append(str(args[2]))

    event.listen(engine.sync_engine, "before_cursor_execute", record)
    try:
        book = await ScheduleProvider(repository).schedules_for_range(
            [user.id for user in users], date(2026, 11, 1), date(2026, 11, 30)
        )
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", record)

    assert len(statements) == 1
    assert all(len(book.versions[user.id]) == 2 for user in users)
    assert book.on(users[3].id, date(2026, 11, 16)).end_time == time(15, 0)


def snapshot(user: User, closure: MonthClosure, *changes: SnapshotScheduleChange) -> MonthSnapshot:
    return MonthSnapshot(
        id=uuid4(),
        closure_id=closure.id,
        user_id=user.id,
        expected_seconds=1,
        worked_seconds=1,
        balance_seconds=0,
        overtime_seconds=0,
        deficit_seconds=0,
        late_seconds=0,
        early_leave_seconds=0,
        counted_days=1,
        days_with_records=1,
        incomplete_days=0,
        absence_days=0,
        unjustified_absence_days=0,
        holiday_days=0,
        start_time=time(8, 0),
        end_time=time(17, 0),
        lunch_minutes=60,
        tolerance_minutes=10,
        work_days=WEEKDAYS,
        schedule_changes=changes,
    )


async def test_snapshot_changes_round_trip_and_are_deleted_with_closure(
    session: AsyncSession,
) -> None:
    ana, bruno = await seed(session, 2)
    closure = MonthClosure(id=uuid4(), month="2026-11", closed_by=ana.id, closed_at=NOW)
    later = SnapshotScheduleChange(
        effective_from=date(2026, 11, 23),
        start_time=time(9, 0),
        end_time=time(14, 0),
        lunch_minutes=0,
        tolerance_minutes=5,
        work_days=WEEKDAYS,
    )
    middle = replace(later, effective_from=date(2026, 11, 16), end_time=time(15, 0))
    repository = SqlAlchemyClosureRepository(session)
    await repository.add(closure, [snapshot(ana, closure, later, middle), snapshot(bruno, closure)])
    await session.commit()

    snapshots = await ClosedMonthReaderImpl(session).get_schedule_snapshots(
        [ana.id, bruno.id], ["2026-11"]
    )

    ana_snapshot = snapshots[(ana.id, "2026-11")]
    assert ana_snapshot.end_time == time(17, 0)
    assert [(item.effective_from, item.end_time) for item in ana_snapshot.changes] == [
        (date(2026, 11, 16), time(15, 0)),
        (date(2026, 11, 23), time(14, 0)),
    ]
    assert ana_snapshot.changes[1].lunch_minutes == 0
    assert snapshots[(bruno.id, "2026-11")].changes == ()

    await repository.delete(closure)
    await session.commit()
    remaining = await session.scalar(select(func.count()).select_from(MonthSnapshotScheduleModel))
    assert remaining == 0
    assert await repository.get_by_month("2026-11") is None
