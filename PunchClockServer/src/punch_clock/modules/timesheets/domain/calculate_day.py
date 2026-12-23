from datetime import datetime, time
from zoneinfo import ZoneInfo

from punch_clock.modules.timesheets.domain.day_calculation import DayCalculation
from punch_clock.modules.timesheets.domain.workday_rules import WorkdayRules

NOT_COUNTED = DayCalculation(
    counts_for_balance=False,
    expected_seconds=0,
    balance_seconds=0,
    late_seconds=0,
    early_leave_seconds=0,
)


def beyond_tolerance(difference: int, tolerance: int) -> int:
    return difference if abs(difference) > tolerance else 0


def seconds_between(earlier: datetime, later: datetime) -> int:
    return int((later - earlier).total_seconds())


def scheduled_at(moment: datetime, wall_time: time) -> datetime:
    return datetime.combine(moment.date(), wall_time, tzinfo=moment.tzinfo)


def calculate_day(
    rules: WorkdayRules,
    worked_seconds: int,
    first_entry_at: datetime | None,
    exit_at: datetime | None,
    has_exit: bool,
    time_zone: str,
) -> DayCalculation:
    if not has_exit:
        return NOT_COUNTED

    expected = rules.expected_seconds if rules.is_work_day else 0
    balance = beyond_tolerance(worked_seconds - expected, rules.tolerance_seconds)

    late = 0
    early_leave = 0
    if rules.is_work_day:
        zone = ZoneInfo(time_zone)
        if first_entry_at is not None:
            entry = first_entry_at.astimezone(zone)
            late = seconds_between(scheduled_at(entry, rules.start_time), entry)
        if exit_at is not None:
            leave = exit_at.astimezone(zone)
            early_leave = seconds_between(leave, scheduled_at(leave, rules.end_time))

    return DayCalculation(
        counts_for_balance=True,
        expected_seconds=expected,
        balance_seconds=balance,
        late_seconds=max(beyond_tolerance(late, rules.tolerance_seconds), 0),
        early_leave_seconds=max(beyond_tolerance(early_leave, rules.tolerance_seconds), 0),
    )
