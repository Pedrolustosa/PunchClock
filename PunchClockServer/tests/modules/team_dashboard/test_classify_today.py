from datetime import date, datetime, time

import pytest

from punch_clock.modules.absences.domain.absence_kind import AbsenceKind
from punch_clock.modules.punches.application.day_summary import summarize_day
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.team_dashboard.domain.classify_today import classify_today
from punch_clock.modules.team_dashboard.domain.today_rules import TodayRules
from punch_clock.modules.team_dashboard.domain.today_status import TodayStatus
from tests.fakes import make_user
from tests.modules.timesheets.helpers import RECIFE, local_punch

THURSDAY = date(2026, 12, 17)
SATURDAY = date(2026, 12, 19)
USER = make_user()
WORK_DAY = TodayRules(
    is_work_day=True, start_time=time(8, 0), end_time=time(17, 0), tolerance_minutes=10
)
DAY_OFF = TodayRules(
    is_work_day=False, start_time=time(8, 0), end_time=time(17, 0), tolerance_minutes=10
)


def at(hour: int, minute: int = 0, day: date = THURSDAY) -> datetime:
    return datetime.combine(day, time(hour, minute), tzinfo=RECIFE)


def classify(
    now: datetime,
    punch_types: tuple[PunchType, ...] = (),
    rules: TodayRules = WORK_DAY,
    is_holiday: bool = False,
    absence_kind: str | None = None,
) -> TodayStatus:
    hours = {
        PunchType.ENTRY: 8,
        PunchType.LUNCH_START: 12,
        PunchType.LUNCH_END: 13,
        PunchType.EXIT: 14,
    }
    punches = [
        local_punch(USER.id, now.date(), punch_type, hours[punch_type])
        for punch_type in punch_types
    ]
    return classify_today(now, rules, summarize_day(punches, now), is_holiday, absence_kind)


@pytest.mark.parametrize(
    ("hour", "minute", "expected"),
    [
        (7, 0, TodayStatus.NOT_STARTED),
        (8, 10, TodayStatus.NOT_STARTED),
        (8, 11, TodayStatus.LATE),
        (16, 59, TodayStatus.LATE),
        (17, 0, TodayStatus.NO_SHOW),
        (22, 0, TodayStatus.NO_SHOW),
    ],
)
def test_without_punches_follows_the_schedule(
    hour: int, minute: int, expected: TodayStatus
) -> None:
    assert classify(at(hour, minute)) == expected


def test_holiday_without_punches() -> None:
    assert classify(at(9), is_holiday=True) == TodayStatus.HOLIDAY


@pytest.mark.parametrize("kind", list(AbsenceKind))
def test_absence_without_punches_keeps_the_kind(kind: AbsenceKind) -> None:
    assert classify(at(9), absence_kind=kind.value) == TodayStatus.ABSENT


def test_saturday_without_punches_is_day_off() -> None:
    assert classify(at(9, day=SATURDAY), rules=DAY_OFF) == TodayStatus.DAY_OFF


def test_punches_prevail_over_holiday() -> None:
    assert classify(at(10), (PunchType.ENTRY,), is_holiday=True) == TodayStatus.WORKING


@pytest.mark.parametrize(
    ("punch_types", "expected"),
    [
        ((PunchType.ENTRY,), TodayStatus.WORKING),
        ((PunchType.ENTRY, PunchType.LUNCH_START), TodayStatus.ON_LUNCH),
        ((PunchType.ENTRY, PunchType.LUNCH_START, PunchType.LUNCH_END), TodayStatus.WORKING),
        (
            (PunchType.ENTRY, PunchType.LUNCH_START, PunchType.LUNCH_END, PunchType.EXIT),
            TodayStatus.FINISHED,
        ),
        ((PunchType.ENTRY, PunchType.EXIT), TodayStatus.FINISHED),
    ],
)
def test_punches_define_the_status(
    punch_types: tuple[PunchType, ...], expected: TodayStatus
) -> None:
    assert classify(at(20), punch_types, absence_kind="Vacation") == expected


def test_holiday_wins_over_absence() -> None:
    assert (
        classify(at(9), is_holiday=True, absence_kind=AbsenceKind.VACATION.value)
        == TodayStatus.HOLIDAY
    )


def test_absence_on_a_day_off_is_absent() -> None:
    assert (
        classify(at(9, day=SATURDAY), rules=DAY_OFF, absence_kind=AbsenceKind.VACATION.value)
        == TodayStatus.ABSENT
    )


def test_day_off_ignores_the_schedule_hours() -> None:
    assert classify(at(18, day=SATURDAY), rules=DAY_OFF) == TodayStatus.DAY_OFF
