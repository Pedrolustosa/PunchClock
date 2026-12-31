import csv
import io
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta

import pytest

from punch_clock.modules.closures.application.commands.close_month_command import (
    CloseMonthCommand,
)
from punch_clock.modules.closures.application.handlers.close_month_handler import (
    CloseMonthHandler,
)
from punch_clock.modules.closures.application.snapshot_builder import SnapshotBuilder
from punch_clock.modules.exports.application.export_finisher import ExportFinisher
from punch_clock.modules.exports.application.handlers.export_timesheet_handler import (
    ExportTimesheetHandler,
)
from punch_clock.modules.exports.application.queries.export_timesheet_query import (
    ExportTimesheetQuery,
)
from punch_clock.modules.exports.domain.export_format import ExportFormat, ExportLang
from punch_clock.modules.exports.infrastructure.writers.writer_selector import (
    DocumentWriterSelector,
)
from punch_clock.modules.hour_bank.application.hour_bank_calculator import HourBankCalculator
from punch_clock.modules.inconsistencies.infrastructure.sql_finding_input_reader import (
    SqlFindingInputReader,
)
from punch_clock.modules.reports.application.employee_filter import EmployeeFilter
from punch_clock.modules.reports.application.handlers.monthly_summary_handler import (
    MonthlySummaryHandler,
)
from punch_clock.modules.reports.application.queries.monthly_summary_query import (
    MonthlySummaryQuery,
)
from punch_clock.modules.schedules.application.commands.upsert_schedule_command import (
    UpsertScheduleCommand,
)
from punch_clock.modules.schedules.application.handlers.upsert_schedule_handler import (
    UpsertScheduleHandler,
)
from punch_clock.modules.schedules.domain.work_schedule import EPOCH, WorkSchedule
from punch_clock.modules.team_dashboard.application.handlers.get_team_today_handler import (
    GetTeamTodayHandler,
)
from punch_clock.modules.team_dashboard.application.queries.get_team_today_query import (
    GetTeamTodayQuery,
)
from punch_clock.modules.timesheets.application.month_period import MonthPeriod
from punch_clock.modules.timesheets.application.timesheet_service import TimesheetService
from punch_clock.shared.month_lock import MonthClosedError
from tests.fakes import (
    FakeAuditLogger,
    FakeMonthLock,
    FakeNotificationPublisher,
    FakeTeamAccess,
    FakeUnitOfWork,
    FixedClock,
    InMemoryAbsenceRepository,
    InMemoryAdjustmentRepository,
    InMemoryClosureRepository,
    InMemoryHolidayRepository,
    InMemoryHourBankEntryRepository,
    InMemoryPunchRepository,
    InMemoryScheduleRepository,
    InMemoryUserRepository,
    admin_actor,
)
from tests.modules.closures.helpers import ADMIN, ANA, WEEKDAYS, InMemoryClosedMonthReader
from tests.modules.timesheets.helpers import RECIFE, full_day

NOW = datetime(2026, 12, 24, 15, 0, tzinfo=UTC)
TODAY = date(2026, 12, 24)
HOUR = 3600
OCTOBER, NOVEMBER, DECEMBER = (
    MonthPeriod.parse(month) for month in ("2026-10", "2026-11", "2026-12")
)


def version(
    effective_from: date,
    start: time = time(8, 0),
    end: time = time(17, 0),
    lunch: int = 60,
) -> WorkSchedule:
    return WorkSchedule(
        user_id=ANA.id,
        start_time=start,
        end_time=end,
        lunch_minutes=lunch,
        tolerance_minutes=10,
        work_days=WEEKDAYS,
        updated_at=NOW,
        effective_from=effective_from,
    )


def weekdays(first: date, last: date) -> list[date]:
    days = [first + timedelta(days=offset) for offset in range((last - first).days + 1)]
    return [day for day in days if day.weekday() < 5]


def ana_punches() -> list:
    return [
        punch
        for day in weekdays(date(2026, 10, 1), TODAY - timedelta(days=1))
        for punch in full_day(ANA.id, day)
    ]


class World:
    def __init__(self, versions: list[WorkSchedule]) -> None:
        self.users = InMemoryUserRepository([ADMIN, ANA])
        self.punches = InMemoryPunchRepository(ana_punches())
        self.schedules = InMemoryScheduleRepository(versions)
        self.closures = InMemoryClosureRepository()
        self.reader = InMemoryClosedMonthReader(self.closures, self.users)
        self.clock = FixedClock(NOW)
        self.audit = FakeAuditLogger()

    def timesheets(self, with_closures: bool = True) -> TimesheetService:
        return TimesheetService(
            self.users,
            self.schedules,
            self.punches,
            self.clock,
            RECIFE,
            InMemoryAbsenceRepository(),
            InMemoryHolidayRepository(),
            self.reader if with_closures else None,
        )

    async def close(self, month: str) -> None:
        await CloseMonthHandler(
            self.closures,
            InMemoryAdjustmentRepository([], self.users),
            self.users,
            SnapshotBuilder(self.users, self.punches, self.timesheets(with_closures=False)),
            self.clock,
            RECIFE,
            FakeUnitOfWork(self.closures),
            FakeAuditLogger(),
            FakeNotificationPublisher(),
        ).handle(CloseMonthCommand(month=month, actor_id=ADMIN.id))

    async def write(self, effective_from: date | None, end: time = time(15, 0)):
        handler = UpsertScheduleHandler(
            self.users,
            self.schedules,
            self.clock,
            FakeUnitOfWork(),
            self.audit,
            FakeNotificationPublisher(),
            month_lock=FakeMonthLock(*self.closures.closures),
            time_zone=RECIFE,
        )
        return await handler.handle(
            UpsertScheduleCommand(
                user_id=ANA.id,
                start_time=time(8, 0),
                end_time=end,
                lunch_minutes=60,
                tolerance_minutes=10,
                work_days=tuple(WEEKDAYS),
                actor_id=ADMIN.id,
                effective_from=effective_from,
            )
        )

    async def totals(self, period: MonthPeriod):
        return await self.timesheets().month_totals(ANA.id, period)

    async def days(self, period: MonthPeriod) -> list[tuple[date, int]]:
        timesheet = await self.timesheets().build(ANA.id, str(period))
        return [(day.date, day.expected_seconds) for day in timesheet.days]

    async def bank(self):
        calculator = HourBankCalculator(
            InMemoryHourBankEntryRepository(), self.timesheets(), self.clock, RECIFE
        )
        return (await calculator.calculate(ANA.id, date(2026, 10, 1))).bank

    async def report_row(self, period: MonthPeriod):
        handler = MonthlySummaryHandler(
            self.users,
            self.punches,
            self.timesheets(),
            self.reader,
            self.clock,
            RECIFE,
            FakeTeamAccess(self.users),
        )
        response = await handler.handle(
            MonthlySummaryQuery(month=str(period), filters=EmployeeFilter(), actor=admin_actor())
        )
        [row] = [item for item in response.items if item.employee.id == ANA.id]
        return row

    async def export_rows(self, period: MonthPeriod) -> list[list[str]]:
        handler = ExportTimesheetHandler(
            self.timesheets(),
            self.users,
            self.clock,
            RECIFE,
            ExportFinisher(DocumentWriterSelector(), FakeAuditLogger(), FakeUnitOfWork()),
            FakeTeamAccess(self.users),
        )
        exported = await handler.handle(
            ExportTimesheetQuery(
                actor=admin_actor(ADMIN.id),
                user_id=ANA.id,
                month=str(period),
                format=ExportFormat.CSV,
                lang=ExportLang.EN,
            )
        )
        text = exported.content.decode("utf-8-sig")
        return list(csv.reader(io.StringIO(text, newline=""), delimiter=";"))


async def state(world: World) -> dict:
    return {
        "october": await world.totals(OCTOBER),
        "november": await world.totals(NOVEMBER),
        "december_days": await world.days(DECEMBER),
        "bank": await world.bank(),
    }


async def test_changing_schedule_today_keeps_past_months_and_bank() -> None:
    world = World([version(EPOCH)])
    await world.close("2026-10")
    before = await state(world)

    response = await world.write(None)

    after = await state(world)
    assert response.affected_past_months == []
    assert after == before
    assert before["november"].expected_seconds == 21 * 8 * HOUR
    assert (await world.timesheets().build_view(ANA.id, None)).schedule.end_time == time(15, 0)


async def test_mid_month_change_splits_expected_hours_and_all_views_agree() -> None:
    world = World([version(EPOCH), version(date(2026, 11, 16), end=time(15, 0))])

    totals = await world.totals(NOVEMBER)
    row = await world.report_row(NOVEMBER)
    bank = await world.bank()
    rows = await world.export_rows(NOVEMBER)

    assert totals.expected_seconds == (10 * 8 + 11 * 6) * HOUR
    november_days = dict(await world.days(NOVEMBER))
    assert november_days[date(2026, 11, 13)] == 8 * HOUR
    assert november_days[date(2026, 11, 16)] == 6 * HOUR
    assert (row.expected_seconds, row.worked_seconds, row.balance_seconds) == (
        totals.expected_seconds,
        totals.worked_seconds,
        totals.balance_seconds,
    )
    [bank_november] = [month for month in bank.months if month.month == NOVEMBER]
    assert bank_november.balance_seconds == totals.balance_seconds
    assert any("08:00–15:00" in cell for line in rows for cell in line)


async def test_closed_month_keeps_snapshot_with_mid_month_change() -> None:
    world = World([version(EPOCH), version(date(2026, 11, 16), end=time(15, 0))])
    open_totals = await world.totals(NOVEMBER)

    await world.close("2026-11")
    [snapshot] = next(iter(world.closures.snapshots.values()))
    world.schedules.versions[(ANA.id, date(2026, 11, 16))] = version(
        date(2026, 11, 16), end=time(13, 0)
    )
    world.schedules.versions[(ANA.id, EPOCH)] = version(EPOCH, end=time(18, 0))
    await world.write(None, end=time(14, 0))

    assert snapshot.end_time == time(17, 0)
    assert [(item.effective_from, item.end_time) for item in snapshot.schedule_changes] == [
        (date(2026, 11, 16), time(15, 0))
    ]
    assert await world.totals(NOVEMBER) == open_totals
    assert (await world.report_row(NOVEMBER)).balance_seconds == open_totals.balance_seconds


async def test_closed_month_without_change_stores_no_extra_rows() -> None:
    world = World([version(EPOCH), version(date(2026, 12, 1), end=time(15, 0))])

    await world.close("2026-11")

    [snapshot] = next(iter(world.closures.snapshots.values()))
    assert snapshot.schedule_changes == ()


async def test_retroactive_change_only_moves_affected_months() -> None:
    world = World([version(EPOCH)])
    await world.close("2026-10")
    before = await state(world)

    response = await world.write(date(2026, 11, 16))

    after = await state(world)
    assert response.affected_past_months == ["2026-11", "2026-12"]
    assert after["october"] == before["october"]
    assert after["november"].expected_seconds == (10 * 8 + 11 * 6) * HOUR
    assert after["bank"].balance_seconds == before["bank"].balance_seconds + 28 * 2 * HOUR

    with pytest.raises(MonthClosedError):
        await world.write(date(2026, 10, 20))
    assert after["october"] == await world.totals(OCTOBER)


async def test_team_today_uses_version_in_effect_today() -> None:
    world = World(
        [
            version(EPOCH),
            version(TODAY, start=time(9, 0), end=time(18, 0)),
            version(TODAY + timedelta(days=1), start=time(10, 0), end=time(19, 0)),
        ]
    )
    handler = GetTeamTodayHandler(
        world.users,
        InMemoryPunchRepository(),
        world.schedules,
        InMemoryAbsenceRepository(),
        InMemoryHolidayRepository(),
        FixedClock(datetime.combine(TODAY, time(8, 30), tzinfo=RECIFE)),
        RECIFE,
        FakeTeamAccess(world.users),
    )

    response = await handler.handle(GetTeamTodayQuery(actor=admin_actor()))

    [item] = [entry for entry in response.items if entry.user_id == ANA.id]
    assert item.expected_start == "09:00"


async def test_inconsistencies_use_lunch_of_each_day() -> None:
    monday = date(2026, 12, 14)
    schedules = InMemoryScheduleRepository(
        [
            version(EPOCH),
            version(date(2026, 12, 16), lunch=30),
            replace(version(EPOCH), lunch_minutes=45, user_id=ADMIN.id),
        ]
    )
    punches = InMemoryPunchRepository(
        [
            punch
            for offset in range(5)
            for punch in full_day(ANA.id, monday + timedelta(days=offset))
        ]
    )
    reader = SqlFindingInputReader(
        punches, schedules, InMemoryAbsenceRepository(), InMemoryHolidayRepository(), RECIFE
    )

    result = await reader.read([ANA.id, ADMIN.id], monday, monday + timedelta(days=4))

    assert [day.expected_lunch_minutes for day in result.days] == [60, 60, 30, 30, 30]
    assert schedules.batch_queries == 1
