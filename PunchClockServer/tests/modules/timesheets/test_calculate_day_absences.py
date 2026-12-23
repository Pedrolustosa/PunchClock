from datetime import UTC, date, datetime, time

import pytest

from punch_clock.modules.timesheets.domain.calculate_day import calculate_day
from punch_clock.modules.timesheets.domain.day_calculation import DayCalculation
from punch_clock.modules.timesheets.domain.day_coverage import DayCoverage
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
SATURDAY = WorkdayRules(
    is_work_day=False,
    start_time=time(8, 0),
    end_time=time(17, 0),
    expected_seconds=EIGHT_HOURS,
    tolerance_seconds=TEN_MINUTES,
)
TODAY = date(2026, 12, 23)
PAST = date(2026, 12, 15)
FIRST_PUNCH = date(2026, 12, 1)


def local(hour: int, minute: int = 0, day: date = PAST) -> datetime:
    return datetime(day.year, day.month, day.day, hour + 3, minute, tzinfo=UTC)


def without_punches(
    rules: WorkdayRules = WORK_DAY,
    day: date = PAST,
    coverage: DayCoverage = DayCoverage.NONE,
    first_punch_date: date | None = FIRST_PUNCH,
) -> DayCalculation:
    return calculate_day(
        rules,
        0,
        None,
        None,
        False,
        RECIFE,
        has_punches=False,
        day=day,
        today=TODAY,
        coverage=coverage,
        first_punch_date=first_punch_date,
    )


def with_punches(
    worked: int,
    entry: datetime,
    leave: datetime | None,
    coverage: DayCoverage = DayCoverage.NONE,
    rules: WorkdayRules = WORK_DAY,
) -> DayCalculation:
    return calculate_day(
        rules,
        worked,
        entry,
        leave,
        leave is not None,
        RECIFE,
        has_punches=True,
        day=PAST,
        today=TODAY,
        coverage=coverage,
        first_punch_date=FIRST_PUNCH,
    )


def test_excused_day_without_punches_does_not_count() -> None:
    result = without_punches(coverage=DayCoverage.EXCUSED)

    assert result.counts_for_balance is False
    assert result.expected_seconds == 0
    assert result.balance_seconds == 0
    assert result.is_unjustified_absence is False


def test_excused_day_with_worked_time_becomes_overtime() -> None:
    result = with_punches(3 * 3600, local(8), local(11), coverage=DayCoverage.EXCUSED)

    assert result.counts_for_balance is True
    assert result.expected_seconds == 0
    assert result.balance_seconds == 10800
    assert result.early_leave_seconds == 0


def test_compensation_on_workday_without_punches_is_a_debit() -> None:
    result = without_punches(coverage=DayCoverage.COMPENSATION)

    assert result.counts_for_balance is True
    assert result.expected_seconds == 28800
    assert result.balance_seconds == -28800
    assert result.is_unjustified_absence is False


def test_compensation_on_saturday_has_no_effect() -> None:
    result = without_punches(SATURDAY, date(2026, 12, 12), DayCoverage.COMPENSATION)

    assert result.counts_for_balance is False
    assert result.balance_seconds == 0


def test_compensation_with_complete_punches_uses_normal_calculation() -> None:
    normal = with_punches(EIGHT_HOURS, local(8), local(17))
    compensated = with_punches(EIGHT_HOURS, local(8), local(17), coverage=DayCoverage.COMPENSATION)

    assert compensated == normal
    assert compensated.expected_seconds == 28800
    assert compensated.balance_seconds == 0


def test_unjustified_absence_counts_as_full_debit() -> None:
    result = without_punches()

    assert result.counts_for_balance is True
    assert result.expected_seconds == 28800
    assert result.balance_seconds == -28800
    assert result.is_unjustified_absence is True


def test_first_punch_day_itself_can_be_an_absence() -> None:
    assert without_punches(first_punch_date=PAST).is_unjustified_absence is True


@pytest.mark.parametrize("first_punch_date", [date(2026, 12, 16), None])
def test_before_first_punch_or_without_punches_is_not_an_absence(
    first_punch_date: date | None,
) -> None:
    result = without_punches(first_punch_date=first_punch_date)

    assert result.counts_for_balance is False
    assert result.is_unjustified_absence is False


@pytest.mark.parametrize("day", [TODAY, date(2026, 12, 28)])
def test_today_and_future_without_punches_do_not_count(day: date) -> None:
    result = without_punches(day=day)

    assert result.counts_for_balance is False
    assert result.is_unjustified_absence is False


def test_weekend_without_punches_does_not_count() -> None:
    result = without_punches(SATURDAY, date(2026, 12, 12))

    assert result.counts_for_balance is False
    assert result.is_unjustified_absence is False


def test_incomplete_past_day_is_not_counted_nor_an_absence() -> None:
    result = with_punches(4 * 3600, local(8), None)

    assert result.counts_for_balance is False
    assert result.is_unjustified_absence is False


def test_compensation_today_without_punches_does_not_count() -> None:
    assert without_punches(day=TODAY, coverage=DayCoverage.COMPENSATION).counts_for_balance is False
