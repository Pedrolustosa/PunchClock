from datetime import date
from uuid import uuid4

from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.schedules.domain.default_schedule import default_schedule
from punch_clock.modules.timesheets.application.mappers import (
    to_timesheet_response,
    to_workday_rules,
)
from punch_clock.modules.timesheets.domain.absence_mark import AbsenceMark
from punch_clock.modules.timesheets.domain.build_timesheet import build_timesheet
from punch_clock.modules.timesheets.domain.day_coverage import DayCoverage
from punch_clock.modules.timesheets.domain.month_period import MonthPeriod
from punch_clock.modules.timesheets.domain.timesheet import Timesheet
from tests.modules.timesheets.helpers import NOW, RECIFE, TODAY, full_day, local_punch

USER_ID = uuid4()
RULES = to_workday_rules(default_schedule(USER_ID))
NOVEMBER = MonthPeriod(2026, 11)
VACATION = AbsenceMark(id=uuid4(), kind="Vacation", coverage=DayCoverage.EXCUSED)
COMPENSATION = AbsenceMark(id=uuid4(), kind="Compensation", coverage=DayCoverage.COMPENSATION)
EIGHT_HOURS = 28800


def build(
    punches: list[Punch],
    absences: dict[date, AbsenceMark],
    first_punch_date: date | None,
    period: MonthPeriod = NOVEMBER,
) -> Timesheet:
    by_date: dict[date, list[Punch]] = {}
    for punch in punches:
        by_date.setdefault(punch.work_date, []).append(punch)
    return build_timesheet(
        period,
        TODAY,
        NOW,
        RULES,
        by_date,
        RECIFE.key,
        absences_by_date=absences,
        first_punch_date=first_punch_date,
    )


def november_example() -> Timesheet:
    punches = full_day(USER_ID, date(2026, 11, 23)) + [
        local_punch(USER_ID, date(2026, 11, 24), PunchType.ENTRY, 8),
        local_punch(USER_ID, date(2026, 11, 24), PunchType.LUNCH_START, 12),
        local_punch(USER_ID, date(2026, 11, 24), PunchType.LUNCH_END, 13),
        local_punch(USER_ID, date(2026, 11, 24), PunchType.EXIT, 18),
    ]
    absences = {
        date(2026, 11, 25): VACATION,
        date(2026, 11, 26): VACATION,
        date(2026, 11, 27): VACATION,
        date(2026, 11, 30): COMPENSATION,
    }
    return build(punches, absences, first_punch_date=date(2026, 11, 20))


def test_month_with_vacation_absence_and_compensation_totals() -> None:
    timesheet = november_example()

    assert timesheet.absence_days == 4
    assert timesheet.unjustified_absence_days == 1
    assert timesheet.balance.counted_days == 4
    assert timesheet.balance.expected_seconds == 4 * EIGHT_HOURS
    assert timesheet.balance.overtime_seconds == 3600 + 1800
    assert timesheet.balance.deficit_seconds == 2 * EIGHT_HOURS
    assert timesheet.balance.balance_seconds == 5400 - 57600
    assert (
        timesheet.balance.balance_seconds
        == timesheet.balance.overtime_seconds - timesheet.balance.deficit_seconds
    )


def test_days_carry_absence_and_unjustified_flags() -> None:
    timesheet = november_example()
    days = {day.day: day for day in timesheet.days}

    assert days[date(2026, 11, 20)].calculation.is_unjustified_absence is True
    assert days[date(2026, 11, 19)].calculation.counts_for_balance is False
    assert days[date(2026, 11, 21)].calculation.counts_for_balance is False
    assert days[date(2026, 11, 25)].absence == VACATION
    assert days[date(2026, 11, 25)].calculation.counts_for_balance is False
    assert days[date(2026, 11, 30)].absence == COMPENSATION
    assert days[date(2026, 11, 30)].calculation.balance_seconds == -EIGHT_HOURS
    assert days[date(2026, 11, 30)].calculation.is_unjustified_absence is False
    assert days[date(2026, 11, 24)].absence is None


def test_response_exposes_absence_fields() -> None:
    response = to_timesheet_response(USER_ID, "Ana", RECIFE.key, november_example())
    payload = response.model_dump(by_alias=True, mode="json")
    day_25 = next(day for day in payload["days"] if day["date"] == "2026-11-25")
    day_20 = next(day for day in payload["days"] if day["date"] == "2026-11-20")

    assert day_25["absence"] == {"id": str(VACATION.id), "kind": "Vacation"}
    assert day_25["isUnjustifiedAbsence"] is False
    assert day_20["absence"] is None
    assert day_20["isUnjustifiedAbsence"] is True
    assert payload["totals"]["absenceDays"] == 4
    assert payload["totals"]["unjustifiedAbsenceDays"] == 1


def test_absence_days_count_weekends_inside_the_period() -> None:
    absences = {date(2026, 11, day): VACATION for day in (27, 28, 29)}

    timesheet = build([], absences, first_punch_date=None)

    assert timesheet.absence_days == 3
    assert timesheet.balance.counted_days == 0
