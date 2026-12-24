from datetime import date, time
from uuid import UUID

import pytest

from punch_clock.modules.adjustments.domain.adjustment_kind import AdjustmentKind
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.closures.application.commands.close_month_command import (
    CloseMonthCommand,
)
from punch_clock.modules.closures.domain.exceptions import (
    ClosureBlockedError,
    MonthAlreadyClosedError,
    MonthNotEndedError,
)
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.schedules.domain.weekday import Weekday
from punch_clock.modules.timesheets.application.month_period import MonthPeriod
from punch_clock.modules.timesheets.application.month_summary import MonthSummary
from tests.modules.adjustments.helpers import make_request
from tests.modules.closures.helpers import (
    ADMIN,
    ANA,
    BRUNO,
    CAIO,
    DORA,
    NOW,
    ClosureScenario,
    ana_november,
    make_schedule,
)
from tests.modules.timesheets.helpers import full_day


def close(month: str = "2026-11") -> CloseMonthCommand:
    return CloseMonthCommand(month=month, actor_id=ADMIN.id)


def pending(work_date: date, status: AdjustmentStatus = AdjustmentStatus.PENDING):
    return make_request(
        AdjustmentKind.ADD,
        punch_type=PunchType.EXIT,
        requested_at=NOW,
        user_id=ANA.id,
        work_date=work_date,
        status=status,
    )


def assert_nothing_written(scenario: ClosureScenario) -> None:
    assert scenario.closures.closures == {}
    assert scenario.closures.snapshots == {}
    assert scenario.unit_of_work.commits == 0


async def test_closes_previous_month() -> None:
    scenario = ClosureScenario(punches=ana_november())

    result = await scenario.close_handler().handle(close())

    assert result.closure.month == "2026-11"
    assert result.closure.employee_count == 1
    assert "2026-11" in scenario.closures.closures
    assert scenario.unit_of_work.commits == 1


@pytest.mark.parametrize("month", ["2026-12", "2027-01"])
async def test_rejects_current_and_future_months(month: str) -> None:
    scenario = ClosureScenario(punches=ana_november())

    with pytest.raises(MonthNotEndedError):
        await scenario.close_handler().handle(close(month))

    assert_nothing_written(scenario)


async def test_rejects_closing_twice_without_writing() -> None:
    scenario = ClosureScenario(punches=ana_november())
    await scenario.close_handler().handle(close())
    stored = dict(scenario.closures.closures)

    with pytest.raises(MonthAlreadyClosedError):
        await scenario.close_handler().handle(close())

    assert scenario.closures.closures == stored
    assert scenario.unit_of_work.commits == 1


async def test_pending_adjustment_in_month_blocks_closing() -> None:
    scenario = ClosureScenario(
        punches=ana_november(),
        requests=[pending(date(2026, 11, 4)), pending(date(2026, 11, 30))],
    )

    with pytest.raises(ClosureBlockedError) as error:
        await scenario.close_handler().handle(close())

    assert "2 pending" in error.value.message
    assert_nothing_written(scenario)


async def test_other_months_and_decided_requests_do_not_block() -> None:
    scenario = ClosureScenario(
        punches=ana_november(),
        requests=[
            pending(date(2026, 12, 1)),
            pending(date(2026, 10, 31)),
            pending(date(2026, 11, 4), AdjustmentStatus.APPROVED),
            pending(date(2026, 11, 5), AdjustmentStatus.REJECTED),
            pending(date(2026, 11, 6), AdjustmentStatus.CANCELLED),
        ],
    )

    result = await scenario.close_handler().handle(close())

    assert result.closure.month == "2026-11"


async def test_incomplete_days_do_not_block() -> None:
    scenario = ClosureScenario(punches=ana_november())

    result = await scenario.close_handler().handle(close())

    assert result.employees[0].incomplete_days == 1


async def test_snapshot_includes_only_users_who_had_started() -> None:
    scenario = ClosureScenario(
        users=[ADMIN, ANA, BRUNO, CAIO],
        punches=ana_november() + full_day(BRUNO.id, date(2026, 12, 1)),
    )

    result = await scenario.close_handler().handle(close())

    assert [employee.user.id for employee in result.employees] == [ANA.id]


async def test_inactive_user_with_punches_is_included() -> None:
    scenario = ClosureScenario(
        users=[ADMIN, ANA, DORA],
        punches=ana_november() + full_day(DORA.id, date(2026, 10, 5)),
    )

    result = await scenario.close_handler().handle(close())

    assert [employee.user.full_name for employee in result.employees] == [
        "Ana Souza",
        "Dora Melo",
    ]


async def test_snapshot_fields_match_hand_computed_month() -> None:
    scenario = ClosureScenario(punches=ana_november())

    result = await scenario.close_handler().handle(close())

    employee = result.employees[0]
    assert employee.user.full_name == "Ana Souza"
    assert employee.user.email == "ana@punchclock.dev"
    assert employee.worked_seconds == 30600 + 25800
    assert employee.expected_seconds == 20 * 28800
    assert employee.balance_seconds == 56400 - 576000
    assert employee.overtime_seconds == 1800
    assert employee.deficit_seconds == 3000 + 18 * 28800
    assert employee.late_seconds == 1200
    assert employee.early_leave_seconds == 1800
    assert employee.counted_days == 20
    assert employee.days_with_records == 3
    assert employee.incomplete_days == 1
    assert employee.absence_days == 0
    assert employee.unjustified_absence_days == 18
    assert employee.holiday_days == 0


async def test_snapshot_uses_default_schedule_without_saved_one() -> None:
    scenario = ClosureScenario(punches=ana_november())

    employee = (await scenario.close_handler().handle(close())).employees[0]

    assert (employee.start_time, employee.end_time) == (time(8, 0), time(17, 0))
    assert (employee.lunch_minutes, employee.tolerance_minutes) == (60, 10)
    assert employee.work_days == [
        Weekday.MONDAY,
        Weekday.TUESDAY,
        Weekday.WEDNESDAY,
        Weekday.THURSDAY,
        Weekday.FRIDAY,
    ]


async def test_snapshot_uses_saved_schedule() -> None:
    saved = make_schedule(
        ANA.id,
        start=time(9, 0),
        end=time(15, 0),
        lunch=30,
        tolerance=5,
        work_days=frozenset({Weekday.SATURDAY, Weekday.MONDAY}),
    )
    scenario = ClosureScenario(punches=ana_november(), schedules=[saved])

    employee = (await scenario.close_handler().handle(close())).employees[0]

    assert (employee.start_time, employee.end_time) == (time(9, 0), time(15, 0))
    assert (employee.lunch_minutes, employee.tolerance_minutes) == (30, 5)
    assert employee.work_days == [Weekday.MONDAY, Weekday.SATURDAY]


async def test_close_commits_once_with_clock_and_admin() -> None:
    scenario = ClosureScenario(
        users=[ADMIN, ANA, DORA],
        punches=ana_november() + full_day(DORA.id, date(2026, 11, 9)),
    )

    result = await scenario.close_handler().handle(close())

    closure = scenario.closures.closures["2026-11"]
    assert closure.closed_by == ADMIN.id
    assert closure.closed_at == NOW
    assert len(scenario.closures.snapshots[closure.id]) == 2
    assert scenario.unit_of_work.commits == 1
    assert result.closure.closed_by_name == "Administrator"
    assert result.closure.closed_at == NOW


class FailingSummaries:
    def __init__(self, inner, failing_user: UUID) -> None:
        self._inner = inner
        self._failing_user = failing_user

    async def month_summary(self, user_id: UUID, period: MonthPeriod) -> MonthSummary:
        if user_id == self._failing_user:
            raise RuntimeError("calculation failed")
        return await self._inner.month_summary(user_id, period)


async def test_calculation_failure_writes_nothing() -> None:
    scenario = ClosureScenario(
        users=[ADMIN, ANA, DORA],
        punches=ana_november() + full_day(DORA.id, date(2026, 11, 9)),
    )
    scenario.summaries = FailingSummaries(scenario.summaries, DORA.id)

    with pytest.raises(RuntimeError):
        await scenario.close_handler().handle(close())

    assert_nothing_written(scenario)
