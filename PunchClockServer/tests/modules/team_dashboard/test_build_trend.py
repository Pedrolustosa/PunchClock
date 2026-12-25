from datetime import date, timedelta
from uuid import uuid4

from punch_clock.modules.team_dashboard.domain.attendance_day import AttendanceDay
from punch_clock.modules.team_dashboard.domain.trend import build_trend
from punch_clock.modules.team_dashboard.domain.trend_day import TrendDay

MONDAY = date(2026, 12, 14)


def day(
    current: date,
    is_work_day: bool = True,
    is_excused: bool = False,
    has_punches: bool = False,
    is_unjustified_absence: bool = False,
) -> AttendanceDay:
    return AttendanceDay(
        day=current,
        weekday="",
        is_work_day=is_work_day,
        is_excused=is_excused,
        has_punches=has_punches,
        is_unjustified_absence=is_unjustified_absence,
    )


def test_each_employee_falls_in_one_category() -> None:
    ana, bruno, caio, davi = uuid4(), uuid4(), uuid4(), uuid4()
    days = {
        ana: [day(MONDAY, has_punches=True)],
        bruno: [day(MONDAY, is_unjustified_absence=True)],
        caio: [day(MONDAY, is_excused=True, has_punches=True)],
        davi: [day(MONDAY, is_excused=True)],
    }
    cohort = dict.fromkeys(days, date(2026, 1, 1))

    assert build_trend(days, cohort, MONDAY, MONDAY) == [
        TrendDay(MONDAY, "Monday", present=1, absent=1, excused=2)
    ]


def test_incomplete_day_counts_as_present() -> None:
    ana = uuid4()
    days = {ana: [day(MONDAY, has_punches=True)]}

    assert build_trend(days, {ana: MONDAY}, MONDAY, MONDAY)[0].present == 1


def test_employee_who_started_later_is_left_out() -> None:
    ana, bruno = uuid4(), uuid4()
    tuesday = MONDAY + timedelta(days=1)
    days = {
        ana: [day(MONDAY, has_punches=True), day(tuesday, has_punches=True)],
        bruno: [day(MONDAY, is_unjustified_absence=True), day(tuesday, has_punches=True)],
    }

    trend = build_trend(days, {ana: MONDAY, bruno: tuesday}, MONDAY, tuesday)

    assert trend == [
        TrendDay(MONDAY, "Monday", present=1, absent=0, excused=0),
        TrendDay(tuesday, "Tuesday", present=2, absent=0, excused=0),
    ]


def test_days_nobody_works_are_omitted() -> None:
    ana = uuid4()
    friday, saturday, sunday = date(2026, 12, 11), date(2026, 12, 12), date(2026, 12, 13)
    days = {
        ana: [
            day(friday, has_punches=True),
            day(saturday, is_work_day=False),
            day(sunday, is_work_day=False, has_punches=True),
            day(MONDAY, is_unjustified_absence=True),
        ]
    }

    trend = build_trend(days, {ana: friday}, friday, MONDAY)

    assert [item.day for item in trend] == [friday, MONDAY]


def test_work_day_without_any_category_counts_nothing() -> None:
    ana = uuid4()

    assert build_trend({ana: [day(MONDAY)]}, {ana: MONDAY}, MONDAY, MONDAY) == []


def test_no_employees_gives_an_empty_series() -> None:
    assert build_trend({}, {}, MONDAY, MONDAY + timedelta(days=13)) == []
