from datetime import date, timedelta
from uuid import uuid4

import pytest

from punch_clock.modules.hour_bank.application.commands.create_hour_bank_entry_command import (
    CreateHourBankEntryCommand,
)
from punch_clock.modules.hour_bank.application.handlers.create_hour_bank_entry_handler import (
    CreateHourBankEntryHandler,
)
from punch_clock.modules.hour_bank.application.handlers.get_hour_bank_handler import (
    GetHourBankHandler,
)
from punch_clock.modules.hour_bank.application.queries.get_employee_hour_bank_query import (
    GetEmployeeHourBankQuery,
)
from punch_clock.modules.hour_bank.application.queries.get_my_hour_bank_query import (
    GetMyHourBankQuery,
)
from punch_clock.modules.hour_bank.domain.entry_kind import EntryKind
from punch_clock.modules.hour_bank.domain.exceptions import FutureEntryDateError
from punch_clock.modules.timesheets.application.month_period import MonthPeriod
from punch_clock.modules.users.domain.exceptions import UserNotFoundError
from punch_clock.modules.users.domain.user_role import UserRole
from tests.fakes import (
    FakeAuditLogger,
    FakeMonthLock,
    FakeMonthTotalsProvider,
    FakeNotificationPublisher,
    FakeTeamAccess,
    FakeUnitOfWork,
    FixedClock,
    InMemoryHourBankEntryRepository,
    InMemoryPunchRepository,
    InMemoryUserRepository,
    admin_actor,
    make_user,
)
from tests.modules.hour_bank.helpers import NOW, TODAY, make_entry
from tests.modules.timesheets.helpers import RECIFE, full_day

ANA = make_user(email="ana@punchclock.dev", full_name="Ana Souza")
ADMIN = make_user(email="admin@punchclock.dev", full_name="Administrator", roles=(UserRole.ADMIN,))


def command(**overrides: object) -> CreateHourBankEntryCommand:
    values: dict[str, object] = {
        "user_id": ANA.id,
        "actor_id": ADMIN.id,
        "kind": EntryKind.CREDIT,
        "minutes": 120,
        "work_date": TODAY,
        "reason": "Saldo inicial",
        **overrides,
    }
    return CreateHourBankEntryCommand(**values)


def create_handler(
    entries: InMemoryHourBankEntryRepository, unit_of_work: FakeUnitOfWork
) -> CreateHourBankEntryHandler:
    return CreateHourBankEntryHandler(
        users=InMemoryUserRepository([ANA, ADMIN]),
        entries=entries,
        clock=FixedClock(NOW),
        time_zone=RECIFE,
        unit_of_work=unit_of_work,
        month_lock=FakeMonthLock(),
        audit=FakeAuditLogger(),
        notifications=FakeNotificationPublisher(),
    )


def get_handler(
    punches: InMemoryPunchRepository,
    entries: InMemoryHourBankEntryRepository,
    totals: FakeMonthTotalsProvider,
) -> GetHourBankHandler:
    return GetHourBankHandler(
        users=InMemoryUserRepository([ANA, ADMIN]),
        punches=punches,
        entries=entries,
        month_totals=totals,
        clock=FixedClock(NOW),
        time_zone=RECIFE,
        team=FakeTeamAccess(InMemoryUserRepository()),
    )


async def test_create_rejects_unknown_user() -> None:
    entries = InMemoryHourBankEntryRepository()
    unit_of_work = FakeUnitOfWork()

    with pytest.raises(UserNotFoundError):
        await create_handler(entries, unit_of_work).handle(command(user_id=uuid4()))

    assert entries.entries == {}
    assert unit_of_work.commits == 0


async def test_create_rejects_future_date_without_saving() -> None:
    entries = InMemoryHourBankEntryRepository()
    unit_of_work = FakeUnitOfWork()

    with pytest.raises(FutureEntryDateError):
        await create_handler(entries, unit_of_work).handle(
            command(work_date=TODAY + timedelta(days=1))
        )

    assert entries.entries == {}
    assert unit_of_work.commits == 0


async def test_create_stores_creator_and_clock_time() -> None:
    entries = InMemoryHourBankEntryRepository()
    unit_of_work = FakeUnitOfWork()

    dto = await create_handler(entries, unit_of_work).handle(
        command(kind=EntryKind.DEBIT, minutes=30, reason="  Ajuste  ")
    )

    stored = next(iter(entries.entries.values()))
    assert stored.user_id == ANA.id
    assert stored.created_by == ADMIN.id
    assert stored.created_at == NOW
    assert stored.seconds == 1800
    assert stored.reason == "Ajuste"
    assert unit_of_work.commits == 1
    assert dto.signed_seconds == -1800
    assert dto.created_by_name == "Administrator"


async def test_get_rejects_unknown_user() -> None:
    handler = get_handler(
        InMemoryPunchRepository(), InMemoryHourBankEntryRepository(), FakeMonthTotalsProvider()
    )

    with pytest.raises(UserNotFoundError):
        await handler.handle(GetEmployeeHourBankQuery(user_id=uuid4(), actor=admin_actor()))


async def test_get_calls_month_totals_once_per_month() -> None:
    punches = InMemoryPunchRepository(
        full_day(ANA.id, date(2026, 10, 5)) + full_day(ANA.id, date(2026, 12, 1))
    )
    totals = FakeMonthTotalsProvider(
        {
            MonthPeriod.parse("2026-10"): 3600,
            MonthPeriod.parse("2026-11"): -1800,
            MonthPeriod.parse("2026-12"): 900,
        }
    )

    response = await get_handler(punches, InMemoryHourBankEntryRepository(), totals).handle(
        GetMyHourBankQuery(user_id=ANA.id)
    )

    assert [str(period) for _, period in totals.calls] == ["2026-10", "2026-11", "2026-12"]
    assert all(user_id == ANA.id for user_id, _ in totals.calls)
    assert response.since == "2026-10"
    assert response.balance_seconds == 2700
    assert [month.cumulative_seconds for month in response.months] == [3600, 1800, 2700]
    assert response.entries == []


async def test_get_includes_creator_name_and_orders_entries() -> None:
    older = make_entry(date(2026, 11, 3), user_id=ANA.id, created_by=ADMIN.id, minutes=60)
    newer = make_entry(
        date(2026, 12, 2),
        EntryKind.DEBIT,
        user_id=ANA.id,
        created_by=ADMIN.id,
        minutes=30,
    )
    entries = InMemoryHourBankEntryRepository([older, newer])
    totals = FakeMonthTotalsProvider()

    response = await get_handler(InMemoryPunchRepository(), entries, totals).handle(
        GetEmployeeHourBankQuery(user_id=ANA.id, actor=admin_actor())
    )

    assert response.full_name == "Ana Souza"
    assert response.time_zone == "America/Recife"
    assert [entry.id for entry in response.entries] == [newer.id, older.id]
    assert {entry.created_by_name for entry in response.entries} == {"Administrator"}
    assert response.adjustments_seconds == 1800
    assert response.balance_seconds == 1800
    assert len(totals.calls) == 2
