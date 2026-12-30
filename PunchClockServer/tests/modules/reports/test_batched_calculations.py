from collections.abc import AsyncIterator, Collection
from datetime import date
from uuid import UUID, uuid4

import pytest
from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

import punch_clock.main  # noqa: F401
from punch_clock.core.database import Base
from punch_clock.modules.absences.infrastructure.absence_repository import (
    SqlAlchemyAbsenceRepository,
)
from punch_clock.modules.closures.infrastructure.closed_balance_reader import (
    ClosedBalanceReaderImpl,
)
from punch_clock.modules.closures.infrastructure.closed_month_reader import ClosedMonthReaderImpl
from punch_clock.modules.holidays.infrastructure.holiday_repository import (
    SqlAlchemyHolidayRepository,
)
from punch_clock.modules.hour_bank.application.hour_bank_calculator import HourBankCalculator
from punch_clock.modules.hour_bank.infrastructure.hour_bank_entry_repository import (
    SqlAlchemyHourBankEntryRepository,
)
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.infrastructure.punch_repository import SqlAlchemyPunchRepository
from punch_clock.modules.roles.infrastructure.models import RoleModel
from punch_clock.modules.schedules.infrastructure.schedule_repository import (
    SqlAlchemyScheduleRepository,
)
from punch_clock.modules.timesheets.application.month_period import MonthPeriod
from punch_clock.modules.timesheets.application.timesheet_service import TimesheetService
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.modules.users.infrastructure.user_repository import SqlAlchemyUserRepository
from tests.fakes import (
    FixedClock,
    InMemoryAbsenceRepository,
    InMemoryHourBankEntryRepository,
    InMemoryPunchRepository,
    InMemoryScheduleRepository,
    InMemoryUserRepository,
    make_user,
)
from tests.modules.absences.helpers import make_absence
from tests.modules.hour_bank.helpers import make_entry
from tests.modules.timesheets.helpers import NOW, RECIFE, full_day

FIRST_DAY = date(2026, 10, 1)
WORK_DAYS = (date(2026, 10, 5), date(2026, 11, 3), date(2026, 12, 21))


class CountingPunchRepository(InMemoryPunchRepository):
    def __init__(self, punches: list[Punch]) -> None:
        super().__init__(punches)
        self.batch_calls = 0

    async def list_by_users_and_period(
        self, user_ids: Collection[UUID], start_date: date, end_date: date
    ) -> list[Punch]:
        self.batch_calls += 1
        return await super().list_by_users_and_period(user_ids, start_date, end_date)


def team(size: int) -> list[User]:
    return [make_user(email=f"user{index}@punchclock.dev") for index in range(size)]


def punches_for(users: list[User]) -> list[Punch]:
    return [
        punch
        for index, user in enumerate(users)
        for day in WORK_DAYS[: index % len(WORK_DAYS) + 1]
        for punch in full_day(user.id, day)
    ]


def service(users: list[User], punches: CountingPunchRepository) -> TimesheetService:
    absences = InMemoryAbsenceRepository([make_absence(users[0].id, FIRST_DAY, date(2026, 10, 9))])
    return TimesheetService(
        InMemoryUserRepository(users),
        InMemoryScheduleRepository(),
        punches,
        FixedClock(NOW),
        RECIFE,
        absences,
    )


async def test_batched_timesheets_match_individual_ones_with_one_query() -> None:
    users = team(4)
    punches = CountingPunchRepository(punches_for(users))
    timesheets = service(users, punches)
    period = MonthPeriod.parse("2026-10")
    first_dates = {user.id: FIRST_DAY for user in users}

    batched = await timesheets.assemble_timesheets(users, period, first_dates)
    batch_calls = punches.batch_calls
    individual = {
        user.id: await timesheets.assemble_timesheet(user, period, FIRST_DAY) for user in users
    }

    assert batch_calls == 1
    assert batched == individual


async def test_batched_hour_bank_matches_individual_calculations() -> None:
    users = team(3)
    punches = CountingPunchRepository(punches_for(users))
    entries = InMemoryHourBankEntryRepository([make_entry(date(2026, 11, 10), user_id=users[1].id)])
    calculator = HourBankCalculator(entries, service(users, punches), FixedClock(NOW), RECIFE)
    first_dates = {user.id: FIRST_DAY for user in users}

    batched = await calculator.calculate_many(first_dates)
    batch_calls = punches.batch_calls
    individual = {user.id: await calculator.calculate(user.id, FIRST_DAY) for user in users}

    assert batch_calls == 1
    assert batched == individual


@pytest.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    created = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with created.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    yield created
    await created.dispose()


async def seed(session: AsyncSession, users: list[User]) -> None:
    for role in UserRole:
        session.add(RoleModel(id=uuid4(), name=role.value))
    await session.flush()
    for user in users:
        await SqlAlchemyUserRepository(session).add(user)
    punch_repository = SqlAlchemyPunchRepository(session)
    for punch in punches_for(users):
        await punch_repository.add(punch)
    await session.commit()


def sql_calculator(session: AsyncSession) -> HourBankCalculator:
    timesheets = TimesheetService(
        SqlAlchemyUserRepository(session),
        SqlAlchemyScheduleRepository(session),
        SqlAlchemyPunchRepository(session),
        FixedClock(NOW),
        RECIFE,
        SqlAlchemyAbsenceRepository(session),
        SqlAlchemyHolidayRepository(session),
        ClosedMonthReaderImpl(session),
    )
    return HourBankCalculator(
        SqlAlchemyHourBankEntryRepository(session),
        timesheets,
        FixedClock(NOW),
        RECIFE,
        ClosedBalanceReaderImpl(session),
    )


async def count_statements(engine: AsyncEngine, users: list[User]) -> int:
    statements: list[str] = []

    def record(*args: object) -> None:
        statements.append(str(args[2]))

    async with async_sessionmaker(engine, expire_on_commit=False)() as session:
        calculator = sql_calculator(session)
        event.listen(engine.sync_engine, "before_cursor_execute", record)
        try:
            await calculator.calculate_many({user.id: FIRST_DAY for user in users})
        finally:
            event.remove(engine.sync_engine, "before_cursor_execute", record)
    return len(statements)


async def test_hour_bank_query_count_does_not_grow_with_employees(engine: AsyncEngine) -> None:
    users = team(6)
    async with async_sessionmaker(engine, expire_on_commit=False)() as session:
        await seed(session, users)

    single = await count_statements(engine, users[:1])
    many = await count_statements(engine, users)

    assert many == single
