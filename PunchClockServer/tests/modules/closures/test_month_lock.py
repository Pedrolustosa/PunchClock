from datetime import UTC, date, datetime

import pytest

from punch_clock.modules.absences.application.commands.create_absence_command import (
    CreateAbsenceCommand,
)
from punch_clock.modules.absences.application.commands.delete_absence_command import (
    DeleteAbsenceCommand,
)
from punch_clock.modules.absences.domain.absence_kind import AbsenceKind
from punch_clock.modules.adjustments.application.commands.approve_adjustment_command import (
    ApproveAdjustmentCommand,
)
from punch_clock.modules.adjustments.application.commands.reject_adjustment_command import (
    RejectAdjustmentCommand,
)
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.closures.application.handlers.month_lock_service import (
    MonthLockService,
)
from punch_clock.modules.closures.domain.closure import MonthClosure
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
from punch_clock.modules.holidays.domain.holiday_kind import HolidayKind
from punch_clock.modules.hour_bank.application.commands.create_hour_bank_entry_command import (
    CreateHourBankEntryCommand,
)
from punch_clock.modules.hour_bank.application.handlers.create_hour_bank_entry_handler import (
    CreateHourBankEntryHandler,
)
from punch_clock.modules.hour_bank.domain.entry_kind import EntryKind
from punch_clock.shared.month_lock import MonthClosedError
from tests.fakes import (
    FakeAuditLogger,
    FakeMonthLock,
    FakeNotificationPublisher,
    FakeUnitOfWork,
    FixedClock,
    InMemoryClosureRepository,
    InMemoryHolidayRepository,
    InMemoryHourBankEntryRepository,
    InMemoryUserRepository,
    admin_actor,
)
from tests.modules.absences.helpers import make_absence
from tests.modules.absences.test_absence_handlers import ADMIN as ABSENCE_ADMIN
from tests.modules.absences.test_absence_handlers import ANA as ABSENCE_ANA
from tests.modules.absences.test_absence_handlers import Scenario as AbsenceScenario
from tests.modules.adjustments.decision_helpers import ADMIN as DECISION_ADMIN
from tests.modules.adjustments.decision_helpers import DecisionScenario, add_exit, partial_day
from tests.modules.adjustments.test_adjustment_handlers import Scenario as AdjustmentScenario
from tests.modules.adjustments.test_adjustment_handlers import add_command, incomplete_day
from tests.modules.closures.helpers import ADMIN, ANA, NOW
from tests.modules.holidays.helpers import ADMIN_ID, make_holiday
from tests.modules.timesheets.helpers import RECIFE

NOVEMBER = date(2026, 11, 26)
DECEMBER = date(2026, 12, 10)


def closed_lock() -> FakeMonthLock:
    return FakeMonthLock("2026-11")


async def test_create_adjustment_in_closed_month_is_rejected() -> None:
    scenario = AdjustmentScenario(incomplete_day(day=NOVEMBER))
    scenario.month_lock = closed_lock()

    with pytest.raises(MonthClosedError) as error:
        await scenario.create_handler().handle(add_command(work_date=NOVEMBER))

    assert "2026-11" in error.value.message
    assert error.value.field == "month"
    assert scenario.adjustments.requests == {}
    assert scenario.unit_of_work.commits == 0


async def test_create_adjustment_in_open_month_works() -> None:
    scenario = AdjustmentScenario(incomplete_day(day=DECEMBER))
    scenario.month_lock = closed_lock()

    await scenario.create_handler().handle(add_command(work_date=DECEMBER))

    assert len(scenario.adjustments.requests) == 1


@pytest.mark.parametrize("decision", ["approve", "reject"])
async def test_deciding_adjustment_in_closed_month_is_rejected(decision: str) -> None:
    request = add_exit(work_date=NOVEMBER)
    scenario = DecisionScenario(partial_day(day=NOVEMBER), [request])
    scenario.month_lock = closed_lock()
    before = scenario.punches.snapshot()

    with pytest.raises(MonthClosedError):
        if decision == "approve":
            await scenario.approve_handler().handle(
                ApproveAdjustmentCommand(
                    adjustment_id=request.id, actor=admin_actor(DECISION_ADMIN.id), note=None
                )
            )
        else:
            await scenario.reject_handler().handle(
                RejectAdjustmentCommand(
                    adjustment_id=request.id, actor=admin_actor(DECISION_ADMIN.id), note="Sem prova"
                )
            )

    assert scenario.adjustments.requests[request.id].status == AdjustmentStatus.PENDING
    assert scenario.punches.punches == before
    assert scenario.unit_of_work.commits == 0


@pytest.mark.parametrize("decision", ["approve", "reject"])
async def test_deciding_adjustment_in_open_month_works(decision: str) -> None:
    request = add_exit(work_date=DECEMBER)
    scenario = DecisionScenario(partial_day(day=DECEMBER), [request])
    scenario.month_lock = closed_lock()

    if decision == "approve":
        await scenario.approve_handler().handle(
            ApproveAdjustmentCommand(
                adjustment_id=request.id, actor=admin_actor(DECISION_ADMIN.id), note=None
            )
        )
    else:
        await scenario.reject_handler().handle(
            RejectAdjustmentCommand(
                adjustment_id=request.id, actor=admin_actor(DECISION_ADMIN.id), note="Sem prova"
            )
        )

    assert scenario.adjustments.requests[request.id].status != AdjustmentStatus.PENDING


def absence_command(start: date, end: date) -> CreateAbsenceCommand:
    return CreateAbsenceCommand(
        user_id=ABSENCE_ANA.id,
        kind=AbsenceKind.VACATION,
        start_date=start,
        end_date=end,
        note=None,
        actor_id=ABSENCE_ADMIN.id,
    )


@pytest.mark.parametrize(
    ("start", "end"),
    [(date(2026, 11, 23), date(2026, 11, 27)), (date(2026, 11, 30), date(2026, 12, 2))],
)
async def test_create_absence_touching_closed_month_is_rejected(start: date, end: date) -> None:
    scenario = AbsenceScenario()
    scenario.month_lock = closed_lock()

    with pytest.raises(MonthClosedError):
        await scenario.create_handler().handle(absence_command(start, end))

    assert scenario.absences.absences == {}
    assert scenario.unit_of_work.commits == 0


async def test_create_absence_in_open_month_works() -> None:
    scenario = AbsenceScenario()
    scenario.month_lock = closed_lock()

    await scenario.create_handler().handle(absence_command(date(2026, 12, 1), date(2026, 12, 2)))

    assert len(scenario.absences.absences) == 1


async def test_delete_absence_in_closed_month_is_rejected() -> None:
    absence = make_absence(ABSENCE_ANA.id, date(2026, 11, 30), date(2026, 12, 2))
    scenario = AbsenceScenario([absence])
    scenario.month_lock = closed_lock()

    with pytest.raises(MonthClosedError):
        await scenario.delete_handler().handle(DeleteAbsenceCommand(absence_id=absence.id))

    assert list(scenario.absences.absences) == [absence.id]
    assert scenario.unit_of_work.commits == 0


async def test_delete_absence_in_open_month_works() -> None:
    absence = make_absence(ABSENCE_ANA.id, date(2026, 12, 1))
    scenario = AbsenceScenario([absence])
    scenario.month_lock = closed_lock()

    await scenario.delete_handler().handle(DeleteAbsenceCommand(absence_id=absence.id))

    assert scenario.absences.absences == {}


def holiday_command(day: date) -> CreateHolidayCommand:
    return CreateHolidayCommand(
        day=day, name="Recesso", kind=HolidayKind.COMPANY, actor_id=ADMIN_ID
    )


async def test_create_holiday_in_closed_month_is_rejected() -> None:
    holidays = InMemoryHolidayRepository()
    unit_of_work = FakeUnitOfWork()
    handler = CreateHolidayHandler(
        holidays, FixedClock(NOW), unit_of_work, closed_lock(), FakeAuditLogger()
    )

    with pytest.raises(MonthClosedError):
        await handler.handle(holiday_command(date(2026, 11, 13)))

    assert holidays.holidays == {}
    assert unit_of_work.commits == 0

    await handler.handle(holiday_command(date(2026, 12, 31)))
    assert len(holidays.holidays) == 1


async def test_delete_holiday_in_closed_month_is_rejected() -> None:
    november = make_holiday(date(2026, 11, 20))
    december = make_holiday(date(2026, 12, 25))
    holidays = InMemoryHolidayRepository([november, december])
    unit_of_work = FakeUnitOfWork()
    handler = DeleteHolidayHandler(holidays, unit_of_work, closed_lock(), FakeAuditLogger())

    with pytest.raises(MonthClosedError):
        await handler.handle(DeleteHolidayCommand(holiday_id=november.id))

    assert november.id in holidays.holidays
    assert unit_of_work.commits == 0

    await handler.handle(DeleteHolidayCommand(holiday_id=december.id))
    assert list(holidays.holidays) == [november.id]


async def test_import_skips_dates_in_closed_month() -> None:
    holidays = InMemoryHolidayRepository()
    handler = ImportNationalHolidaysHandler(
        holidays, FixedClock(NOW), FakeUnitOfWork(), closed_lock(), FakeAuditLogger()
    )

    result = await handler.handle(ImportNationalHolidaysCommand(year=2026, actor_id=ADMIN_ID))

    dates = {holiday.date for holiday in holidays.holidays.values()}
    assert {date(2026, 11, 2), date(2026, 11, 15), date(2026, 11, 20)}.isdisjoint(dates)
    assert date(2026, 12, 25) in dates
    assert result.skipped == 3
    assert result.created == 7


def entry_command(work_date: date) -> CreateHourBankEntryCommand:
    return CreateHourBankEntryCommand(
        user_id=ANA.id,
        actor_id=ADMIN.id,
        kind=EntryKind.CREDIT,
        minutes=60,
        work_date=work_date,
        reason="Saldo inicial",
    )


async def test_hour_bank_entry_in_closed_month_is_rejected() -> None:
    entries = InMemoryHourBankEntryRepository()
    unit_of_work = FakeUnitOfWork()
    handler = CreateHourBankEntryHandler(
        InMemoryUserRepository([ANA, ADMIN]),
        entries,
        FixedClock(NOW),
        RECIFE,
        unit_of_work,
        closed_lock(),
        FakeAuditLogger(),
        FakeNotificationPublisher(),
    )

    with pytest.raises(MonthClosedError):
        await handler.handle(entry_command(date(2026, 11, 10)))

    assert entries.entries == {}
    assert unit_of_work.commits == 0

    await handler.handle(entry_command(date(2026, 12, 10)))
    assert len(entries.entries) == 1


async def test_month_lock_service_checks_every_month_of_period() -> None:
    closures = InMemoryClosureRepository()
    await closures.add(
        MonthClosure(
            id=ADMIN.id,
            month="2026-11",
            closed_by=ADMIN.id,
            closed_at=datetime(2026, 12, 1, tzinfo=UTC),
        ),
        [],
    )
    service = MonthLockService(closures)

    assert await service.is_closed(date(2026, 11, 1))
    assert not await service.is_closed(date(2026, 12, 1))
    await service.ensure_open(date(2026, 12, 1))
    await service.ensure_period_open(date(2026, 12, 1), date(2027, 1, 5))
    with pytest.raises(MonthClosedError):
        await service.ensure_period_open(date(2026, 10, 25), date(2026, 11, 2))
