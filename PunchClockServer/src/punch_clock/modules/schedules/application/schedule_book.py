from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Self
from uuid import UUID

from punch_clock.modules.schedules.domain.default_schedule import default_schedule
from punch_clock.modules.schedules.domain.schedule_resolver import resolve_schedule_for_date
from punch_clock.modules.schedules.domain.work_schedule import WorkSchedule


def by_effective_from(version: WorkSchedule) -> date:
    return version.effective_from


def versions_needed(versions: Iterable[WorkSchedule], start: date, end: date) -> list[WorkSchedule]:
    ordered = sorted(versions, key=by_effective_from)
    if not ordered:
        return []
    started = [version for version in ordered if version.effective_from <= start]
    first = started[-1] if started else ordered[0]
    return [first] + [version for version in ordered if start < version.effective_from <= end]


@dataclass(frozen=True, slots=True)
class ScheduleBook:
    versions: Mapping[UUID, tuple[WorkSchedule, ...]] = field(default_factory=dict)

    @classmethod
    def of(cls, versions: Iterable[WorkSchedule]) -> Self:
        grouped: defaultdict[UUID, list[WorkSchedule]] = defaultdict(list)
        for version in versions:
            grouped[version.user_id].append(version)
        return cls(
            {
                user_id: tuple(sorted(items, key=by_effective_from))
                for user_id, items in grouped.items()
            }
        )

    def on(self, user_id: UUID, day: date) -> WorkSchedule:
        resolved = resolve_schedule_for_date(self.versions.get(user_id, ()), day)
        return resolved or default_schedule(user_id)

    def segments(self, user_id: UUID, start: date, end: date) -> list[tuple[date, WorkSchedule]]:
        result = [(start, self.on(user_id, start))]
        for version in self.versions.get(user_id, ()):
            if start < version.effective_from <= end and version != result[-1][1]:
                result.append((version.effective_from, version))
        return result
