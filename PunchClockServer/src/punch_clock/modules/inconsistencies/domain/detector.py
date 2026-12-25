from collections import defaultdict
from collections.abc import Callable, Sequence
from datetime import date, datetime, timedelta
from uuid import UUID

from punch_clock.modules.inconsistencies.domain.day_punches import (
    ENTRY,
    EXIT,
    LUNCH_END,
    LUNCH_START,
    DayPunches,
)
from punch_clock.modules.inconsistencies.domain.finding import Finding, FindingFacts
from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode
from punch_clock.modules.inconsistencies.domain.severity import Severity
from punch_clock.modules.inconsistencies.domain.stats import median, median_absolute_deviation
from punch_clock.modules.inconsistencies.domain.thresholds import (
    IDENTICAL_DAYS,
    JUSTIFIED_ABSENCE_KINDS,
    LONG_DAY_MINUTES,
    MAD_SCALE,
    MAX_LUNCH_RATIO,
    MIN_IDENTICAL_PUNCHES,
    MIN_LUNCH_RATIO,
    MIN_OUTLIER_MINUTES,
    MIN_REFERENCE_DAYS,
    OUTLIER_MAD_FACTOR,
    QUICK_SUCCESSION_MINUTES,
    REFERENCE_DAYS,
    UNUSUAL_HOUR_END,
    UNUSUAL_HOUR_START,
)

SECONDS_PER_MINUTE = 60

Rule = Callable[[DayPunches, Sequence[DayPunches]], FindingFacts | None]


def clock_time(value: datetime) -> str:
    return value.strftime("%H:%M")


def minutes_of(value: datetime) -> float:
    return value.hour * 60 + value.minute + value.second / SECONDS_PER_MINUTE


def format_minutes_of_day(total: float) -> str:
    rounded = round(total) % (24 * 60)
    return f"{rounded // 60:02d}:{rounded % 60:02d}"


def seconds_between(start: datetime, end: datetime) -> float:
    return (end - start).total_seconds()


def lunch_seconds(day: DayPunches) -> float | None:
    start = day.first_of(LUNCH_START)
    end = day.first_of(LUNCH_END)
    if start is None or end is None or end.at < start.at:
        return None
    return seconds_between(start.at, end.at)


def signature(day: DayPunches) -> tuple[str, ...]:
    return tuple(clock_time(punch.at) for punch in day.punches)


def identical_times(day: DayPunches, previous: Sequence[DayPunches]) -> FindingFacts | None:
    if not day.is_work_day or len(day.punches) < MIN_IDENTICAL_PUNCHES:
        return None
    earlier = [item for item in previous if item.is_work_day and item.punches]
    window = earlier[-(IDENTICAL_DAYS - 1) :]
    if len(window) < IDENTICAL_DAYS - 1:
        return None
    expected = signature(day)
    if any(signature(item) != expected for item in window):
        return None
    return {"days": IDENTICAL_DAYS, "times": ", ".join(expected)}


def entry_minutes(day: DayPunches) -> float | None:
    if not day.punches or day.punches[0].type != ENTRY:
        return None
    return minutes_of(day.punches[0].at)


def entry_time_outlier(day: DayPunches, previous: Sequence[DayPunches]) -> FindingFacts | None:
    entry = entry_minutes(day)
    if entry is None:
        return None
    earliest = day.work_date - timedelta(days=REFERENCE_DAYS)
    reference = [
        value
        for item in previous
        if earliest <= item.work_date < day.work_date and (value := entry_minutes(item)) is not None
    ]
    if len(reference) < MIN_REFERENCE_DAYS:
        return None
    center = median(reference)
    limit = max(
        OUTLIER_MAD_FACTOR * MAD_SCALE * median_absolute_deviation(reference), MIN_OUTLIER_MINUTES
    )
    difference = abs(entry - center)
    if difference <= limit:
        return None
    return {
        "entry": clock_time(day.punches[0].at),
        "median": format_minutes_of_day(center),
        "diffMinutes": round(difference),
    }


def lunch_out_of_range(day: DayPunches, previous: Sequence[DayPunches]) -> FindingFacts | None:
    expected = day.expected_lunch_minutes
    actual = lunch_seconds(day)
    if not expected or actual is None:
        return None
    expected_seconds = expected * SECONDS_PER_MINUTE
    if MIN_LUNCH_RATIO * expected_seconds <= actual <= MAX_LUNCH_RATIO * expected_seconds:
        return None
    return {"actualMinutes": int(actual // SECONDS_PER_MINUTE), "expectedMinutes": expected}


def long_day(day: DayPunches, previous: Sequence[DayPunches]) -> FindingFacts | None:
    entry = day.first_of(ENTRY)
    exit_punch = day.first_of(EXIT)
    if entry is None or exit_punch is None or exit_punch.at <= entry.at:
        return None
    worked = seconds_between(entry.at, exit_punch.at) - (lunch_seconds(day) or 0)
    if worked <= LONG_DAY_MINUTES * SECONDS_PER_MINUTE:
        return None
    return {"workedMinutes": int(worked // SECONDS_PER_MINUTE)}


def quick_succession(day: DayPunches, previous: Sequence[DayPunches]) -> FindingFacts | None:
    for first, second in zip(day.punches, day.punches[1:], strict=False):
        gap = seconds_between(first.at, second.at)
        if 0 <= gap < QUICK_SUCCESSION_MINUTES * SECONDS_PER_MINUTE:
            return {
                "first": clock_time(first.at),
                "second": clock_time(second.at),
                "seconds": int(gap),
            }
    return None


def punch_during_absence(day: DayPunches, previous: Sequence[DayPunches]) -> FindingFacts | None:
    if day.is_holiday or not day.punches or day.absence_kind not in JUSTIFIED_ABSENCE_KINDS:
        return None
    return {"absenceKind": day.absence_kind}


def unusual_hour(day: DayPunches, previous: Sequence[DayPunches]) -> FindingFacts | None:
    unusual = [
        clock_time(punch.at)
        for punch in day.punches
        if punch.at.hour >= UNUSUAL_HOUR_START or punch.at.hour < UNUSUAL_HOUR_END
    ]
    if not unusual:
        return None
    return {"times": ", ".join(unusual)}


RULES: tuple[tuple[InconsistencyCode, Severity, Rule], ...] = (
    (InconsistencyCode.IDENTICAL_TIMES, Severity.MEDIUM, identical_times),
    (InconsistencyCode.ENTRY_TIME_OUTLIER, Severity.LOW, entry_time_outlier),
    (InconsistencyCode.LUNCH_OUT_OF_RANGE, Severity.MEDIUM, lunch_out_of_range),
    (InconsistencyCode.LONG_DAY, Severity.HIGH, long_day),
    (InconsistencyCode.QUICK_SUCCESSION, Severity.LOW, quick_succession),
    (InconsistencyCode.PUNCH_DURING_ABSENCE, Severity.HIGH, punch_during_absence),
    (InconsistencyCode.UNUSUAL_HOUR, Severity.MEDIUM, unusual_hour),
)


def detect_day(day: DayPunches, previous: Sequence[DayPunches]) -> list[Finding]:
    findings: list[Finding] = []
    for code, severity, rule in RULES:
        facts = rule(day, previous)
        if facts is not None:
            findings.append(Finding(day.user_id, day.work_date, code, severity, facts))
    return findings


def detect_findings(days: Sequence[DayPunches], history: Sequence[DayPunches]) -> list[Finding]:
    by_user: defaultdict[UUID, dict[date, DayPunches]] = defaultdict(dict)
    for item in [*history, *days]:
        if item.punches:
            by_user[item.user_id][item.work_date] = item
    ordered = {
        user_id: sorted(items.values(), key=lambda item: item.work_date)
        for user_id, items in by_user.items()
    }
    findings: list[Finding] = []
    seen: set[tuple[UUID, date]] = set()
    for day in days:
        if not day.punches or (day.user_id, day.work_date) in seen:
            continue
        seen.add((day.user_id, day.work_date))
        previous = [item for item in ordered[day.user_id] if item.work_date < day.work_date]
        findings.extend(detect_day(day, previous))
    return findings
