from collections.abc import Iterable
from datetime import date, timedelta

from punch_clock.modules.schedules.domain.work_schedule import WorkSchedule


def newest_first(versions: Iterable[WorkSchedule]) -> list[WorkSchedule]:
    return sorted(versions, key=lambda version: version.effective_from, reverse=True)


def upcoming_version(versions: Iterable[WorkSchedule], today: date) -> WorkSchedule | None:
    future = [version for version in versions if version.effective_from > today]
    return min(future, key=lambda version: version.effective_from) if future else None


def month_key(day: date) -> str:
    return f"{day.year:04d}-{day.month:02d}"


def months_between(start: date, end: date) -> list[str]:
    months: list[str] = []
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        months.append(f"{year:04d}-{month:02d}")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return months


def affected_past_months(
    others: Iterable[WorkSchedule], effective_from: date, today: date
) -> list[str]:
    if effective_from >= today:
        return []
    end = today
    following = upcoming_version(others, effective_from)
    if following is not None:
        end = min(end, following.effective_from - timedelta(days=1))
    return months_between(effective_from, end) if end >= effective_from else []
