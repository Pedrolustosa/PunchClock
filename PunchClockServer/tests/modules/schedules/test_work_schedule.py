from datetime import date, time
from uuid import uuid4

import pytest

from punch_clock.modules.schedules.domain.default_schedule import default_schedule
from punch_clock.modules.schedules.domain.exceptions import InvalidWorkScheduleError
from punch_clock.modules.schedules.domain.weekday import Weekday
from punch_clock.modules.schedules.domain.work_schedule import WorkSchedule

WEEKDAYS = frozenset(
    {Weekday.MONDAY, Weekday.TUESDAY, Weekday.WEDNESDAY, Weekday.THURSDAY, Weekday.FRIDAY}
)


def make_schedule(
    start: time = time(8, 0),
    end: time = time(17, 0),
    lunch: int = 60,
    tolerance: int = 10,
    work_days: frozenset[Weekday] = WEEKDAYS,
) -> WorkSchedule:
    return WorkSchedule(
        user_id=uuid4(),
        start_time=start,
        end_time=end,
        lunch_minutes=lunch,
        tolerance_minutes=tolerance,
        work_days=work_days,
    )


@pytest.mark.parametrize(
    ("start", "end", "lunch", "expected"),
    [
        (time(8, 0), time(17, 0), 60, 480),
        (time(8, 0), time(12, 0), 0, 240),
        (time(7, 30), time(16, 45), 45, 510),
    ],
)
def test_daily_minutes(start: time, end: time, lunch: int, expected: int) -> None:
    assert make_schedule(start=start, end=end, lunch=lunch).daily_minutes == expected


@pytest.mark.parametrize(
    "overrides",
    [
        pytest.param({"start": time(9, 0), "end": time(9, 0)}, id="end-equal-start"),
        pytest.param({"start": time(18, 0), "end": time(8, 0)}, id="end-before-start"),
        pytest.param({"lunch": -1}, id="negative-lunch"),
        pytest.param({"start": time(8, 0), "end": time(12, 0), "lunch": 240}, id="lunch-equal"),
        pytest.param({"start": time(8, 0), "end": time(10, 0), "lunch": 150}, id="lunch-longer"),
        pytest.param({"lunch": 241}, id="lunch-above-limit"),
        pytest.param({"tolerance": -1}, id="negative-tolerance"),
        pytest.param({"tolerance": 61}, id="tolerance-above-limit"),
        pytest.param({"work_days": frozenset()}, id="no-work-days"),
    ],
)
def test_invalid_schedule_is_rejected(overrides: dict[str, object]) -> None:
    with pytest.raises(InvalidWorkScheduleError):
        make_schedule(**overrides)


@pytest.mark.parametrize(
    ("day", "work_days", "expected"),
    [
        (date(2026, 12, 21), WEEKDAYS, True),
        (date(2026, 12, 21), frozenset({Weekday.SUNDAY}), False),
        (date(2026, 12, 27), WEEKDAYS, False),
        (date(2026, 12, 27), WEEKDAYS | {Weekday.SUNDAY}, True),
    ],
)
def test_is_work_day(day: date, work_days: frozenset[Weekday], expected: bool) -> None:
    assert make_schedule(work_days=work_days).is_work_day(day) is expected


def test_weekday_from_date() -> None:
    assert Weekday.from_date(date(2026, 12, 21)) == Weekday.MONDAY
    assert Weekday.from_date(date(2026, 12, 27)) == Weekday.SUNDAY


def test_default_schedule() -> None:
    user_id = uuid4()

    schedule = default_schedule(user_id)

    assert schedule.user_id == user_id
    assert schedule.start_time == time(8, 0)
    assert schedule.end_time == time(17, 0)
    assert schedule.lunch_minutes == 60
    assert schedule.tolerance_minutes == 10
    assert schedule.work_days == WEEKDAYS
    assert schedule.daily_minutes == 480
    assert schedule.updated_at is None
