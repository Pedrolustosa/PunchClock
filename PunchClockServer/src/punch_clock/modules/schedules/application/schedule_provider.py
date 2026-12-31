from collections import defaultdict
from collections.abc import Collection
from datetime import date
from uuid import UUID

from punch_clock.modules.schedules.application.ports.schedule_repository import (
    ScheduleRepository,
)
from punch_clock.modules.schedules.application.schedule_book import ScheduleBook, versions_needed
from punch_clock.modules.schedules.domain.work_schedule import WorkSchedule


class ScheduleProvider:
    def __init__(self, schedules: ScheduleRepository) -> None:
        self._schedules = schedules

    async def schedules_for_range(
        self, user_ids: Collection[UUID], start: date, end: date
    ) -> ScheduleBook:
        by_user: defaultdict[UUID, list[WorkSchedule]] = defaultdict(list)
        for version in await self._schedules.list_versions_for_users(user_ids):
            by_user[version.user_id].append(version)
        return ScheduleBook.of(
            version
            for versions in by_user.values()
            for version in versions_needed(versions, start, end)
        )

    async def schedule_on(self, user_id: UUID, day: date) -> WorkSchedule:
        return ScheduleBook.of(await self._schedules.list_versions(user_id)).on(user_id, day)
