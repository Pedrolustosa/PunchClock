from collections.abc import Collection
from datetime import date, datetime
from typing import Protocol
from uuid import UUID

from punch_clock.modules.schedules.domain.work_schedule import WorkSchedule


class ScheduleRepository(Protocol):
    async def list_versions(self, user_id: UUID) -> list[WorkSchedule]: ...

    async def list_versions_for_users(self, user_ids: Collection[UUID]) -> list[WorkSchedule]: ...

    async def get_version(self, user_id: UUID, effective_from: date) -> WorkSchedule | None: ...

    async def upsert_version(self, schedule: WorkSchedule) -> None: ...

    async def ensure_base_version(self, user_id: UUID, updated_at: datetime) -> bool: ...
