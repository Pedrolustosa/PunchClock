from datetime import UTC, datetime, time

import pytest

from punch_clock.modules.timesheets.domain.calculate_day import calculate_day
from punch_clock.modules.timesheets.domain.day_calculation import DayCalculation
from punch_clock.modules.timesheets.domain.workday_rules import WorkdayRules

RECIFE = "America/Recife"
EIGHT_HOURS = 8 * 3600
TEN_MINUTES = 10 * 60
WORK_DAY = WorkdayRules(
    is_work_day=True,
    start_time=time(8, 0),
    end_time=time(17, 0),
    expected_seconds=EIGHT_HOURS,
    tolerance_seconds=TEN_MINUTES,
)
DAY_OFF = WorkdayRules(
    is_work_day=False,
    start_time=time(8, 0),
    end_time=time(17, 0),
    expected_seconds=EIGHT_HOURS,
    tolerance_seconds=TEN_MINUTES,
)
NO_TOLERANCE = WorkdayRules(
    is_work_day=True,
    start_time=time(8, 0),
    end_time=time(17, 0),
    expected_seconds=EIGHT_HOURS,
    tolerance_seconds=0,
)


def local(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, 21, hour + 3, minute, tzinfo=UTC)


def hours(value: int, minutes: int = 0) -> int:
    return value * 3600 + minutes * 60


def finished(rules: WorkdayRules, worked: int, entry: datetime, leave: datetime) -> DayCalculation:
    return calculate_day(rules, worked, entry, leave, True, RECIFE)


@pytest.mark.parametrize(
    ("worked", "balance"),
    [
        (hours(8, 9), 0),
        (hours(8, 10), 0),
        (hours(8, 11), 660),
        (hours(7, 52), 0),
        (hours(7, 50), 0),
        (hours(7, 49), -660),
        (hours(7, 45), -900),
        (hours(10), 7200),
    ],
)
def test_balance_applies_daily_tolerance(worked: int, balance: int) -> None:
    result = finished(WORK_DAY, worked, local(8), local(17))

    assert result.counts_for_balance is True
    assert result.expected_seconds == EIGHT_HOURS
    assert result.balance_seconds == balance


@pytest.mark.parametrize(("worked", "balance"), [(hours(8, 1), 60), (hours(7, 59), -60)])
def test_zero_tolerance_counts_every_minute(worked: int, balance: int) -> None:
    assert finished(NO_TOLERANCE, worked, local(8), local(17)).balance_seconds == balance


@pytest.mark.parametrize(("worked", "balance"), [(hours(0, 8), 0), (hours(3), 10800)])
def test_day_off_has_no_expected_time(worked: int, balance: int) -> None:
    result = finished(DAY_OFF, worked, local(5), local(20))

    assert result.counts_for_balance is True
    assert result.expected_seconds == 0
    assert result.balance_seconds == balance
    assert result.late_seconds == 0
    assert result.early_leave_seconds == 0


@pytest.mark.parametrize(
    ("entry", "late"),
    [(local(8), 0), (local(8, 10), 0), (local(8, 11), 660), (local(7, 30), 0)],
)
def test_late_arrival_beyond_tolerance(entry: datetime, late: int) -> None:
    assert finished(WORK_DAY, hours(8), entry, local(17)).late_seconds == late


def test_late_arrival_uses_the_utc_punch() -> None:
    entry = datetime(2026, 12, 21, 11, 11, tzinfo=UTC)

    assert finished(WORK_DAY, hours(8), entry, local(17)).late_seconds == 660


@pytest.mark.parametrize(
    ("leave", "early"),
    [(local(17), 0), (local(16, 50), 0), (local(16, 49), 660), (local(17, 30), 0)],
)
def test_early_leave_beyond_tolerance(leave: datetime, early: int) -> None:
    assert finished(WORK_DAY, hours(8), local(8), leave).early_leave_seconds == early


@pytest.mark.parametrize(("time_zone", "late"), [("America/Recife", 660), ("UTC", 11460)])
def test_late_arrival_uses_the_work_time_zone(time_zone: str, late: int) -> None:
    entry = datetime(2026, 12, 21, 11, 11, tzinfo=UTC)
    leave = datetime(2026, 12, 21, 20, 0, tzinfo=UTC)

    result = calculate_day(WORK_DAY, hours(8), entry, leave, True, time_zone)

    assert result.late_seconds == late


def test_late_and_early_leave_do_not_change_the_balance() -> None:
    result = finished(WORK_DAY, hours(8), local(8, 30), local(16, 30))

    assert result.late_seconds == 1800
    assert result.early_leave_seconds == 1800
    assert result.balance_seconds == 0


@pytest.mark.parametrize("entry", [None, local(8)])
def test_day_without_exit_does_not_count(entry: datetime | None) -> None:
    result = calculate_day(WORK_DAY, hours(4), entry, None, False, RECIFE)

    assert result == DayCalculation(
        counts_for_balance=False,
        expected_seconds=0,
        balance_seconds=0,
        late_seconds=0,
        early_leave_seconds=0,
    )
