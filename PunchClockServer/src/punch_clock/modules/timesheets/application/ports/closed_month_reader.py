from collections.abc import Collection
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Protocol
from uuid import UUID

from punch_clock.modules.schedules.application.work_schedule import Weekday


@dataclass(frozen=True, slots=True)
class ClosureInfo:
    closed_at: datetime
    closed_by_name: str


@dataclass(frozen=True, slots=True)
class ScheduleSnapshotChange:
    effective_from: date
    start_time: time
    end_time: time
    lunch_minutes: int
    tolerance_minutes: int
    work_days: frozenset[Weekday]


@dataclass(frozen=True, slots=True)
class ScheduleSnapshot:
    start_time: time
    end_time: time
    lunch_minutes: int
    tolerance_minutes: int
    work_days: frozenset[Weekday]
    changes: tuple[ScheduleSnapshotChange, ...] = ()


class ClosedMonthReader(Protocol):
    async def get_closure(self, month: str) -> ClosureInfo | None: ...

    async def get_schedule_snapshots(
        self, user_ids: Collection[UUID], months: Collection[str]
    ) -> dict[tuple[UUID, str], ScheduleSnapshot]: ...
