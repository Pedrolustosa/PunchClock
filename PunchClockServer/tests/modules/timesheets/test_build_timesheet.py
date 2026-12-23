from datetime import date, time, timedelta
from uuid import uuid4

from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.schedules.domain.default_schedule import default_schedule
from punch_clock.modules.schedules.domain.weekday import Weekday
from punch_clock.modules.schedules.domain.work_schedule import WorkSchedule
from punch_clock.modules.timesheets.application.mappers import to_workday_rules
from punch_clock.modules.timesheets.domain.build_timesheet import build_timesheet
from punch_clock.modules.timesheets.domain.month_period import MonthPeriod
from punch_clock.modules.timesheets.domain.timesheet import Timesheet
from punch_clock.modules.timesheets.domain.timesheet_day import TimesheetDay
from tests.modules.timesheets.helpers import NOW, RECIFE, TODAY, full_day, local_punch

USER_ID = uuid4()
DECEMBER = MonthPeriod(2026, 12)
SCHEDULE = default_schedule(USER_ID)


def build(
    punches: list[Punch] | None = None,
    period: MonthPeriod = DECEMBER,
    schedule: WorkSchedule = SCHEDULE,
) -> Timesheet:
    by_date: dict[date, list[Punch]] = {}
    for punch in punches or []:
        by_date.setdefault(punch.work_date, []).append(punch)
    return build_timesheet(period, TODAY, NOW, to_workday_rules(schedule), by_date, RECIFE.key)


def day_of(timesheet: Timesheet, number: int) -> TimesheetDay:
    return timesheet.days[number - 1]


def test_one_row_per_day_in_order() -> None:
    timesheet = build()

    assert [day.day for day in timesheet.days] == DECEMBER.days()
    assert len(timesheet.days) == 31


def test_work_days_follow_the_schedule() -> None:
    timesheet = build()

    assert day_of(timesheet, 21).weekday == Weekday.MONDAY
    assert day_of(timesheet, 21).is_work_day is True
    assert day_of(timesheet, 25).is_work_day is True
    assert day_of(timesheet, 19).weekday == Weekday.SATURDAY
    assert day_of(timesheet, 19).is_work_day is False
    assert day_of(timesheet, 20).is_work_day is False


def test_work_days_follow_a_custom_schedule() -> None:
    weekend = WorkSchedule(
        user_id=USER_ID,
        start_time=time(9, 0),
        end_time=time(15, 0),
        lunch_minutes=0,
        tolerance_minutes=0,
        work_days=frozenset({Weekday.SATURDAY}),
    )

    timesheet = build(schedule=weekend)

    assert [day.day.day for day in timesheet.days if day.is_work_day] == [5, 12, 19, 26]


def test_complete_day_has_worked_and_lunch_time() -> None:
    day = day_of(build(full_day(USER_ID, date(2026, 12, 21))), 21)

    assert [punch.type for punch in day.punches] == list(PunchType)
    assert day.worked == timedelta(hours=8, minutes=30)
    assert day.lunch == timedelta(hours=1)
    assert day.is_incomplete is False


def test_past_day_without_exit_counts_only_closed_intervals() -> None:
    back_from_lunch = full_day(USER_ID, date(2026, 12, 22))[:3]
    only_entry = [local_punch(USER_ID, date(2026, 12, 18), PunchType.ENTRY, 8)]
    on_lunch = full_day(USER_ID, date(2026, 12, 17))[:2]

    timesheet = build(back_from_lunch + only_entry + on_lunch)

    assert day_of(timesheet, 22).is_incomplete is True
    assert day_of(timesheet, 22).worked == timedelta(hours=4)
    assert day_of(timesheet, 22).lunch == timedelta(hours=1)
    assert day_of(timesheet, 18).is_incomplete is True
    assert day_of(timesheet, 18).worked == timedelta()
    assert day_of(timesheet, 17).worked == timedelta(hours=4)
    assert day_of(timesheet, 17).lunch == timedelta()


def test_past_day_without_punches_is_empty_and_not_incomplete() -> None:
    day = day_of(build(), 16)

    assert day.punches == ()
    assert day.worked == timedelta()
    assert day.is_incomplete is False
    assert day.is_future is False
    assert day.calculation.counts_for_balance is False
    assert day.calculation.is_unjustified_absence is False


def test_past_workday_without_punches_after_first_punch_is_an_absence() -> None:
    timesheet = build_timesheet(
        DECEMBER,
        TODAY,
        NOW,
        to_workday_rules(SCHEDULE),
        {},
        RECIFE.key,
        first_punch_date=date(2026, 12, 1),
    )

    assert day_of(timesheet, 16).calculation.is_unjustified_absence is True
    assert day_of(timesheet, 16).calculation.counts_for_balance is True
    assert day_of(timesheet, 16).is_incomplete is False


def test_today_without_exit_uses_now_and_is_not_incomplete() -> None:
    entry = local_punch(USER_ID, TODAY, PunchType.ENTRY, 8)

    today = day_of(build([entry]), 23)

    assert today.is_today is True
    assert today.is_incomplete is False
    assert today.worked == NOW - entry.punched_at == timedelta(hours=7)


def test_future_days_of_current_month_are_empty() -> None:
    timesheet = build()

    future = [day for day in timesheet.days if day.is_future]
    assert [day.day.day for day in future] == list(range(24, 32))
    assert all(not day.punches and day.worked == timedelta() for day in future)
    assert not any(day.is_incomplete for day in future)


def test_is_today_marks_exactly_one_day_in_current_month_only() -> None:
    assert [day.day for day in build().days if day.is_today] == [TODAY]

    november = build(period=MonthPeriod(2026, 11))
    assert not any(day.is_today or day.is_future for day in november.days)


def test_late_night_punch_belongs_to_its_work_date() -> None:
    late = local_punch(USER_ID, date(2026, 12, 15), PunchType.ENTRY, 23, 30)
    assert late.punched_at.date() == date(2026, 12, 16)

    timesheet = build([late])

    assert day_of(timesheet, 15).punches == (late,)
    assert day_of(timesheet, 16).punches == ()


def test_punches_are_listed_in_chronological_order() -> None:
    punches = full_day(USER_ID, date(2026, 12, 21))

    day = day_of(build(list(reversed(punches))), 21)

    assert list(day.punches) == punches


def test_totals_sum_days() -> None:
    punches = (
        full_day(USER_ID, date(2026, 12, 21))
        + full_day(USER_ID, date(2026, 12, 22))[:3]
        + [local_punch(USER_ID, date(2026, 12, 18), PunchType.ENTRY, 8)]
        + [local_punch(USER_ID, TODAY, PunchType.ENTRY, 8)]
    )

    timesheet = build(punches)

    assert timesheet.worked == timedelta(hours=8, minutes=30) + timedelta(hours=4) + timedelta(
        hours=7
    )
    assert timesheet.days_with_records == 4
    assert timesheet.incomplete_days == 2
