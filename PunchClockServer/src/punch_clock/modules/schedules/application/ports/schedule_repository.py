from typing import Protocol
from uuid import UUID

from punch_clock.modules.schedules.domain.work_schedule import WorkSchedule


class ScheduleRepository(Protocol):
    async def get_by_user_id(self, user_id: UUID) -> WorkSchedule | None: ...

    async def list_all(self) -> list[WorkSchedule]: ...

    async def save(self, schedule: WorkSchedule) -> None: ...
