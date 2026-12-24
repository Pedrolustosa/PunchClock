from datetime import UTC, date, datetime
from uuid import uuid4

import pytest

from punch_clock.modules.holidays.application.commands.create_holiday_command import (
    CreateHolidayCommand,
)
from punch_clock.modules.holidays.application.commands.delete_holiday_command import (
    DeleteHolidayCommand,
)
from punch_clock.modules.holidays.application.commands.import_national_holidays_command import (
    ImportNationalHolidaysCommand,
)
from punch_clock.modules.holidays.application.handlers.create_holiday_handler import (
    CreateHolidayHandler,
)
from punch_clock.modules.holidays.application.handlers.delete_holiday_handler import (
    DeleteHolidayHandler,
)
from punch_clock.modules.holidays.application.handlers.import_national_holidays_handler import (
    ImportNationalHolidaysHandler,
)
from punch_clock.modules.holidays.application.handlers.list_holidays_handler import (
    ListHolidaysHandler,
)
from punch_clock.modules.holidays.application.queries.list_holidays_query import (
    ListHolidaysQuery,
)
from punch_clock.modules.holidays.domain.exceptions import (
    HolidayAlreadyExistsError,
    HolidayNotFoundError,
)
from punch_clock.modules.holidays.domain.holiday_kind import HolidayKind
from punch_clock.modules.schedules.domain.weekday import Weekday
from tests.fakes import (
    FakeAuditLogger,
    FakeMonthLock,
    FakeUnitOfWork,
    FixedClock,
    InMemoryHolidayRepository,
)
from tests.modules.holidays.helpers import ADMIN_ID, NOW, make_holiday
from tests.modules.timesheets.helpers import RECIFE


def create_command(day: date = date(2026, 12, 24), name: str = "Recesso") -> CreateHolidayCommand:
    return CreateHolidayCommand(day=day, name=name, kind=HolidayKind.COMPANY, actor_id=ADMIN_ID)


async def test_create_records_author_and_clock_time() -> None:
    holidays = InMemoryHolidayRepository()
    unit_of_work = FakeUnitOfWork()

    result = await CreateHolidayHandler(
        holidays, FixedClock(NOW), unit_of_work, FakeMonthLock(), FakeAuditLogger()
    ).handle(create_command())

    saved = holidays.holidays[result.id]
    assert saved.created_by == ADMIN_ID
    assert saved.created_at == NOW
    assert saved.kind == HolidayKind.COMPANY
    assert result.date == date(2026, 12, 24)
    assert result.weekday == Weekday.THURSDAY
    assert unit_of_work.commits == 1


async def test_create_on_existing_date_is_a_conflict() -> None:
    existing = make_holiday(date(2026, 12, 24), name="Véspera")
    holidays = InMemoryHolidayRepository([existing])
    unit_of_work = FakeUnitOfWork()

    with pytest.raises(HolidayAlreadyExistsError):
        await CreateHolidayHandler(
            holidays, FixedClock(NOW), unit_of_work, FakeMonthLock(), FakeAuditLogger()
        ).handle(create_command())

    assert list(holidays.holidays.values()) == [existing]
    assert unit_of_work.commits == 0


async def test_delete_unknown_holiday_is_not_found() -> None:
    unit_of_work = FakeUnitOfWork()

    with pytest.raises(HolidayNotFoundError):
        await DeleteHolidayHandler(
            InMemoryHolidayRepository(), unit_of_work, FakeMonthLock(), FakeAuditLogger()
        ).handle(DeleteHolidayCommand(holiday_id=uuid4()))

    assert unit_of_work.commits == 0


async def test_delete_frees_the_date_for_a_new_holiday() -> None:
    existing = make_holiday(date(2026, 12, 24))
    holidays = InMemoryHolidayRepository([existing])
    unit_of_work = FakeUnitOfWork()

    await DeleteHolidayHandler(holidays, unit_of_work, FakeMonthLock(), FakeAuditLogger()).handle(
        DeleteHolidayCommand(holiday_id=existing.id)
    )
    result = await CreateHolidayHandler(
        holidays, FixedClock(NOW), unit_of_work, FakeMonthLock(), FakeAuditLogger()
    ).handle(create_command())

    assert existing.id not in holidays.holidays
    assert result.id in holidays.holidays
    assert unit_of_work.commits == 2


async def test_import_is_idempotent() -> None:
    holidays = InMemoryHolidayRepository()
    unit_of_work = FakeUnitOfWork()
    handler = ImportNationalHolidaysHandler(
        holidays, FixedClock(NOW), unit_of_work, FakeMonthLock(), FakeAuditLogger()
    )
    command = ImportNationalHolidaysCommand(year=2026, actor_id=ADMIN_ID)

    first = await handler.handle(command)
    second = await handler.handle(command)

    assert (first.created, first.skipped) == (10, 0)
    assert [item.date for item in first.items] == sorted(item.date for item in first.items)
    assert all(item.kind == HolidayKind.NATIONAL for item in first.items)
    assert (second.created, second.skipped, second.items) == (0, 10, [])
    assert len(holidays.holidays) == 10
    assert all(holiday.created_by == ADMIN_ID for holiday in holidays.holidays.values())
    assert unit_of_work.commits == 2


async def test_import_keeps_existing_holiday_untouched() -> None:
    christmas = make_holiday(date(2026, 12, 25), name="Natal da empresa", kind=HolidayKind.COMPANY)
    holidays = InMemoryHolidayRepository([christmas])
    unit_of_work = FakeUnitOfWork()

    result = await ImportNationalHolidaysHandler(
        holidays, FixedClock(NOW), unit_of_work, FakeMonthLock(), FakeAuditLogger()
    ).handle(ImportNationalHolidaysCommand(year=2026, actor_id=ADMIN_ID))

    assert (result.created, result.skipped) == (9, 1)
    assert date(2026, 12, 25) not in [item.date for item in result.items]
    assert holidays.holidays[christmas.id] == christmas
    assert len(holidays.holidays) == 10
    assert unit_of_work.commits == 1


async def test_list_returns_only_the_requested_year_sorted() -> None:
    holidays = InMemoryHolidayRepository(
        [
            make_holiday(date(2027, 1, 1)),
            make_holiday(date(2026, 12, 25)),
            make_holiday(date(2026, 4, 3)),
            make_holiday(date(2025, 12, 25)),
        ]
    )

    result = await ListHolidaysHandler(holidays, FixedClock(NOW), RECIFE).handle(
        ListHolidaysQuery(year=2026)
    )

    assert result.year == 2026
    assert [item.date for item in result.items] == [date(2026, 4, 3), date(2026, 12, 25)]


async def test_list_without_year_uses_current_year_in_work_time_zone() -> None:
    holidays = InMemoryHolidayRepository(
        [make_holiday(date(2026, 12, 25)), make_holiday(date(2027, 1, 1))]
    )
    clock = FixedClock(datetime(2027, 1, 1, 2, 0, tzinfo=UTC))

    result = await ListHolidaysHandler(holidays, clock, RECIFE).handle(ListHolidaysQuery(year=None))

    assert result.year == 2026
    assert [item.date for item in result.items] == [date(2026, 12, 25)]
