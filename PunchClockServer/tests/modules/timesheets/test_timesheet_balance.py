from datetime import date
from uuid import uuid4

from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.schedules.domain.default_schedule import default_schedule
from punch_clock.modules.timesheets.application.mappers import (
    to_timesheet_response,
    to_workday_rules,
)
from punch_clock.modules.timesheets.domain.build_timesheet import build_timesheet
from punch_clock.modules.timesheets.domain.month_period import MonthPeriod
from punch_clock.modules.timesheets.domain.timesheet import Timesheet
from punch_clock.modules.timesheets.domain.timesheet_day import TimesheetDay
from tests.modules.timesheets.helpers import NOW, RECIFE, TODAY, local_punch

USER_ID = uuid4()
RULES = to_workday_rules(default_schedule(USER_ID))


def build(punches: list[Punch], first_punch_date: date | None = None) -> Timesheet:
    by_date: dict[date, list[Punch]] = {}
    for punch in punches:
        by_date.setdefault(punch.work_date, []).append(punch)
    return build_timesheet(
        MonthPeriod(2026, 12),
        TODAY,
        NOW,
        RULES,
        by_date,
        RECIFE.key,
        first_punch_date=first_punch_date,
    )


def day_of(timesheet: Timesheet, number: int) -> TimesheetDay:
    return timesheet.days[number - 1]


def worked_day(
    day: int, entry: tuple[int, int], leave: tuple[int, int], lunch: bool = True
) -> list[Punch]:
    on = date(2026, 12, day)
    punches = [local_punch(USER_ID, on, PunchType.ENTRY, *entry)]
    if lunch:
        punches += [
            local_punch(USER_ID, on, PunchType.LUNCH_START, 12),
            local_punch(USER_ID, on, PunchType.LUNCH_END, 13),
        ]
    return [*punches, local_punch(USER_ID, on, PunchType.EXIT, *leave)]


def test_days_that_do_not_count_are_zeroed() -> None:
    incomplete = worked_day(22, (8, 0), (17, 0))[:3]
    today_running = [local_punch(USER_ID, TODAY, PunchType.ENTRY, 8)]

    timesheet = build(incomplete + today_running)

    for number in (18, 20, 22, 23, 28):
        calculation = day_of(timesheet, number).calculation
        assert calculation.counts_for_balance is False
        assert calculation.expected_seconds == 0
        assert calculation.balance_seconds == 0
        assert calculation.late_seconds == 0
        assert calculation.early_leave_seconds == 0
    assert timesheet.balance.counted_days == 0


def test_past_workday_without_punches_follows_the_first_punch_date() -> None:
    before_first = build([], first_punch_date=date(2026, 12, 19))
    after_first = build([], first_punch_date=date(2026, 12, 1))

    assert day_of(before_first, 18).calculation.counts_for_balance is False
    assert day_of(after_first, 18).calculation.counts_for_balance is True
    assert day_of(after_first, 18).calculation.is_unjustified_absence is True
    assert day_of(after_first, 18).calculation.balance_seconds == -28800
    assert day_of(after_first, 20).calculation.counts_for_balance is False
    assert day_of(after_first, 23).calculation.counts_for_balance is False


def test_today_with_exit_counts() -> None:
    timesheet = build(worked_day(23, (8, 0), (14, 0)))

    today = day_of(timesheet, 23).calculation
    assert today.counts_for_balance is True
    assert today.expected_seconds == 8 * 3600
    assert today.balance_seconds == -3 * 3600
    assert today.early_leave_seconds == 3 * 3600


def test_month_example_totals() -> None:
    extra = worked_day(14, (8, 0), (18, 0))
    deficit = worked_day(15, (8, 30), (17, 0))
    within = worked_day(16, (8, 5), (17, 3))
    incomplete = [local_punch(USER_ID, date(2026, 12, 17), PunchType.ENTRY, 8)]
    saturday = worked_day(19, (9, 0), (12, 0), lunch=False)

    timesheet = build(extra + deficit + within + incomplete + saturday)

    extra_worked = 9 * 3600
    deficit_worked = 7 * 3600 + 30 * 60
    within_worked = 7 * 3600 + 58 * 60
    saturday_worked = 3 * 3600
    expected = 3 * 8 * 3600
    overtime = (extra_worked - 8 * 3600) + saturday_worked
    missing = 8 * 3600 - deficit_worked
    late = 30 * 60

    totals = timesheet.balance
    assert day_of(timesheet, 14).calculation.balance_seconds == 3600
    assert day_of(timesheet, 15).calculation.balance_seconds == -1800
    assert day_of(timesheet, 15).calculation.late_seconds == late
    assert day_of(timesheet, 16).calculation.balance_seconds == 0
    assert day_of(timesheet, 16).calculation.late_seconds == 0
    assert day_of(timesheet, 19).calculation.balance_seconds == saturday_worked
    assert day_of(timesheet, 19).calculation.expected_seconds == 0
    assert totals.expected_seconds == expected
    assert totals.overtime_seconds == overtime == 14400
    assert totals.deficit_seconds == missing == 1800
    assert totals.balance_seconds == overtime - missing == 12600
    assert totals.late_seconds == late
    assert totals.early_leave_seconds == 0
    assert totals.counted_days == 4
    assert timesheet.worked.total_seconds() == (
        extra_worked + deficit_worked + within_worked + saturday_worked
    )


def test_worked_total_includes_days_that_do_not_count() -> None:
    complete = worked_day(14, (8, 0), (17, 0))
    incomplete = worked_day(22, (8, 0), (17, 0))[:3]
    today_running = [local_punch(USER_ID, TODAY, PunchType.ENTRY, 8)]

    timesheet = build(complete + incomplete + today_running)

    assert timesheet.balance.counted_days == 1
    assert timesheet.worked.total_seconds() == 8 * 3600 + 4 * 3600 + 7 * 3600


def test_response_exposes_day_and_total_fields() -> None:
    timesheet = build(worked_day(21, (8, 0), (17, 11)) + worked_day(22, (8, 20), (17, 0)))

    response = to_timesheet_response(USER_ID, "Ana", RECIFE.key, timesheet)

    day = next(item for item in response.days if item.date == date(2026, 12, 21))
    assert day.model_dump(by_alias=True, include={"worked_seconds", "expected_seconds"}) == {
        "workedSeconds": 29460,
        "expectedSeconds": 28800,
    }
    assert (day.balance_seconds, day.late_seconds, day.counts_for_balance) == (660, 0, True)
    totals = response.totals
    assert totals.balance_seconds == totals.overtime_seconds - totals.deficit_seconds
    assert (totals.late_seconds, totals.counted_days, totals.days_with_records) == (1200, 2, 2)
