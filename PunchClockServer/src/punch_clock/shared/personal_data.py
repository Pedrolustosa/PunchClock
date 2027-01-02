from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Protocol, Self
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ErasureReport:
    table: str
    rows: int


class PersonalDataEraser(Protocol):
    async def erase(self, user_id: UUID, anonymized_name: str) -> ErasureReport: ...


@dataclass(frozen=True, slots=True)
class UserActivity:
    last_activity: date | None = None
    months: frozenset[str] = frozenset()
    has_pending_adjustments: bool = False

    @classmethod
    def combine(cls, activities: Iterable[Self]) -> Self:
        items = list(activities)
        dates = [item.last_activity for item in items if item.last_activity is not None]
        return cls(
            last_activity=max(dates) if dates else None,
            months=frozenset().union(*(item.months for item in items)),
            has_pending_adjustments=any(item.has_pending_adjustments for item in items),
        )


class UserActivityReader(Protocol):
    async def activity(self, user_id: UUID) -> UserActivity: ...


def month_key(day: date) -> str:
    return f"{day.year:04d}-{day.month:02d}"


def months_between(start: date, end: date) -> set[str]:
    months: set[str] = set()
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        months.add(f"{year:04d}-{month:02d}")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return months
