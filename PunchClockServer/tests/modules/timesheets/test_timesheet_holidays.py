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
from punch_clock.modules.timesheets.domain.holiday_mark import HolidayMark
from punch_clock.modules.timesheets.domain.month_period import MonthPeriod
from punch_clock.modules.timesheets.domain.timesheet import Timesheet
from punch_clock.modules.timesheets.domain.timesheet_day import TimesheetDay
from tests.modules.timesheets.helpers import NOW, RECIFE, TODAY, full_day, local_punch

USER_ID = uuid4()
RULES = to_workday_rules(default_schedule(USER_ID))
NOVEMBER = MonthPeriod(2026, 11)
FINADOS = HolidayMark(id=uuid4(), name="Finados", kind="National")
REPUBLICA = HolidayMark(id=uuid4(), name="Proclamação da República", kind="National")
CONSCIENCIA = HolidayMark(id=uuid4(), name="Dia da Consciência Negra", kind="National")
RECESSO = HolidayMark(id=uuid4(), name="Recesso", kind="Company")
VACATION = AbsenceMark(id=uuid4(), kind="Vacation", coverage=DayCoverage.EXCUSED)
COMPENSATION = AbsenceMark(id=uuid4(), kind="Compensation", coverage=DayCoverage.COMPENSATION)
EIGHT_HOURS = 28800


def build(
    punches: list[Punch],
    holidays: dict[date, HolidayMark],
    absences: dict[date, AbsenceMark] | None = None,
    first_punch_date: date | None = date(2026, 11, 2),
) -> Timesheet:
    by_date: dict[date, list[Punch]] = {}
    for punch in punches:
        by_date.setdefault(punch.work_date, []).append(punch)
    return build_timesheet(
        NOVEMBER,
        TODAY,
        NOW,
        RULES,
        by_date,
        RECIFE.key,
        absences_by_date=absences,
        first_punch_date=first_punch_date,
        holidays_by_date=holidays,
    )


def day_of(timesheet: Timesheet, day: int) -> TimesheetDay:
    return timesheet.days[day - 1]


def test_holiday_on_workday_without_punches_is_not_an_absence() -> None:
    day = day_of(build([], {date(2026, 11, 20): CONSCIENCIA}), 20)

    assert day.holiday == CONSCIENCIA
    assert day.calculation.counts_for_balance is False
    assert day.calculation.expected_seconds == 0
    assert day.calculation.is_unjustified_absence is False


def test_same_workday_without_holiday_is_an_absence() -> None:
    day = day_of(build([], {}), 20)

    assert day.calculation.is_unjustified_absence is True
    assert day.calculation.balance_seconds == -EIGHT_HOURS


def test_work_on_holiday_becomes_overtime() -> None:
    punches = [
        local_punch(USER_ID, date(2026, 11, 20), PunchType.ENTRY, 8),
        local_punch(USER_ID, date(2026, 11, 20), PunchType.EXIT, 12),
    ]

    day = day_of(build(punches, {date(2026, 11, 20): CONSCIENCIA}), 20)

    assert day.calculation.counts_for_balance is True
    assert day.calculation.expected_seconds == 0
    assert day.calculation.balance_seconds == 14400
    assert day.calculation.late_seconds == 0
    assert day.calculation.early_leave_seconds == 0


def test_holiday_prevails_over_compensation_without_debit() -> None:
    day = day_of(
        build([], {date(2026, 11, 20): CONSCIENCIA}, {date(2026, 11, 20): COMPENSATION}), 20
    )

    assert day.calculation.counts_for_balance is False
    assert day.calculation.balance_seconds == 0
    assert day.absence == COMPENSATION
    assert day.holiday == CONSCIENCIA


def test_holiday_with_vacation_shows_both_without_extra_effect() -> None:
    timesheet = build([], {date(2026, 11, 20): CONSCIENCIA}, {date(2026, 11, 20): VACATION})
    day = day_of(timesheet, 20)

    assert day.calculation.counts_for_balance is False
    assert day.absence == VACATION
    assert day.holiday == CONSCIENCIA
    assert timesheet.absence_days == 1
    assert timesheet.holiday_days == 1


def test_holiday_on_saturday_is_shown_without_effect() -> None:
    punches = full_day(USER_ID, date(2026, 11, 14))
    without = build(punches, {})
    with_holiday = build(punches, {date(2026, 11, 14): RECESSO})

    assert day_of(with_holiday, 14).holiday == RECESSO
    assert day_of(with_holiday, 14).calculation == day_of(without, 14).calculation
    assert with_holiday.holiday_days == 0
    assert with_holiday.balance == without.balance


def test_holiday_days_count_only_workdays() -> None:
    timesheet = build(
        [],
        {
            date(2026, 11, 2): FINADOS,
            date(2026, 11, 15): REPUBLICA,
            date(2026, 11, 20): CONSCIENCIA,
        },
    )

    assert timesheet.holiday_days == 2


def november_example() -> Timesheet:
    punches = [
        punch
        for day in (18, 23, 24, 25, 26, 27, 30)
        for punch in full_day(USER_ID, date(2026, 11, day))
    ]
    holidays = {
        date(2026, 11, 2): FINADOS,
        date(2026, 11, 15): REPUBLICA,
        date(2026, 11, 20): CONSCIENCIA,
    }
    return build(punches, holidays, first_punch_date=date(2026, 11, 18))


def test_month_with_two_workday_holidays_and_one_absence() -> None:
    timesheet = november_example()

    assert timesheet.holiday_days == 2
    assert timesheet.unjustified_absence_days == 1
    assert [day.day.day for day in timesheet.days if day.calculation.is_unjustified_absence] == [19]
    assert timesheet.balance.counted_days == 8
    assert timesheet.balance.expected_seconds == 230400
    assert timesheet.balance.overtime_seconds == 12600
    assert timesheet.balance.deficit_seconds == 28800
    assert timesheet.balance.balance_seconds == -16200


def test_response_exposes_day_holiday_and_holiday_days() -> None:
    response = to_timesheet_response(USER_ID, "Ana", RECIFE.key, november_example())
    payload = response.model_dump(by_alias=True, mode="json")

    assert payload["totals"]["holidayDays"] == 2
    assert payload["days"][19]["holiday"] == {
        "id": str(CONSCIENCIA.id),
        "name": "Dia da Consciência Negra",
        "kind": "National",
    }
    assert payload["days"][18]["holiday"] is None
    assert payload["days"][18]["isUnjustifiedAbsence"] is True
