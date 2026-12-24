from datetime import UTC, date, datetime, time

from punch_clock.modules.closures.application.commands.close_month_command import (
    CloseMonthCommand,
)
from punch_clock.modules.timesheets.application.ports.closed_month_reader import (
    ClosureInfo,
    ScheduleSnapshot,
)
from punch_clock.modules.timesheets.application.timesheet_service import TimesheetService
from tests.fakes import (
    FakeClosedMonthReader,
    FixedClock,
    InMemoryAbsenceRepository,
    InMemoryHolidayRepository,
    InMemoryPunchRepository,
    InMemoryScheduleRepository,
    InMemoryUserRepository,
)
from tests.modules.closures.helpers import (
    ADMIN,
    ANA,
    NOW,
    WEEKDAYS,
    ClosureScenario,
    ana_november,
    make_schedule,
)
from tests.modules.timesheets.helpers import RECIFE, full_day

CLOSED_AT = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)
SNAPSHOT = ScheduleSnapshot(
    start_time=time(8, 0),
    end_time=time(17, 0),
    lunch_minutes=60,
    tolerance_minutes=10,
    work_days=WEEKDAYS,
)


def service(reader: FakeClosedMonthReader) -> TimesheetService:
    punches = InMemoryPunchRepository(ana_november() + full_day(ANA.id, date(2026, 12, 1)))
    return TimesheetService(
        InMemoryUserRepository([ADMIN, ANA]),
        InMemoryScheduleRepository([make_schedule(ANA.id)]),
        punches,
        FixedClock(NOW),
        RECIFE,
        InMemoryAbsenceRepository(),
        InMemoryHolidayRepository(),
        reader,
    )


def closed_november() -> FakeClosedMonthReader:
    return FakeClosedMonthReader(
        {"2026-11": ClosureInfo(closed_at=CLOSED_AT, closed_by_name="Administrator")},
        {(ANA.id, "2026-11"): SNAPSHOT},
    )


async def test_closed_month_uses_snapshot_schedule_and_shows_closure() -> None:
    result = await service(closed_november()).build(ANA.id, "2026-11")

    assert result.closure is not None
    assert result.closure.closed_at == CLOSED_AT
    assert result.closure.closed_by_name == "Administrator"
    assert result.totals.late_seconds == 1200
    assert result.totals.early_leave_seconds == 1800


async def test_open_month_uses_current_schedule_without_closure() -> None:
    result = await service(closed_november()).build(ANA.id, "2026-12")

    assert result.closure is None
    first = next(day for day in result.days if day.date == date(2026, 12, 1))
    assert first.late_seconds == 0
    assert first.early_leave_seconds == 1800


async def test_closed_month_without_snapshot_uses_current_schedule() -> None:
    reader = FakeClosedMonthReader(
        {"2026-11": ClosureInfo(closed_at=CLOSED_AT, closed_by_name="Administrator")}
    )

    result = await service(reader).build(ANA.id, "2026-11")

    assert result.closure is not None
    assert result.totals.late_seconds == 0
    assert result.totals.early_leave_seconds == 7200


async def test_recalculated_closed_month_equals_snapshot() -> None:
    scenario = ClosureScenario(
        punches=ana_november(),
        schedules=[
            make_schedule(ANA.id, start=time(8, 0), end=time(17, 0), lunch=60, tolerance=10)
        ],
    )
    closed = await scenario.close_handler().handle(
        CloseMonthCommand(month="2026-11", actor_id=ADMIN.id)
    )
    scenario.schedules.schedules[ANA.id] = make_schedule(ANA.id)

    result = await scenario.timesheets(with_closures=True).build(ANA.id, "2026-11")

    snapshot = closed.employees[0]
    totals = result.totals
    assert result.closure is not None
    assert result.closure.closed_by_name == "Administrator"
    assert (
        totals.expected_seconds,
        totals.worked_seconds,
        totals.balance_seconds,
        totals.overtime_seconds,
        totals.deficit_seconds,
        totals.late_seconds,
        totals.early_leave_seconds,
        totals.counted_days,
        totals.days_with_records,
        totals.incomplete_days,
        totals.absence_days,
        totals.unjustified_absence_days,
        totals.holiday_days,
    ) == (
        snapshot.expected_seconds,
        snapshot.worked_seconds,
        snapshot.balance_seconds,
        snapshot.overtime_seconds,
        snapshot.deficit_seconds,
        snapshot.late_seconds,
        snapshot.early_leave_seconds,
        snapshot.counted_days,
        snapshot.days_with_records,
        snapshot.incomplete_days,
        snapshot.absence_days,
        snapshot.unjustified_absence_days,
        snapshot.holiday_days,
    )
