from datetime import date, datetime
from typing import Protocol
from uuid import UUID

from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_type import PunchType


class PunchCorrector(Protocol):
    async def add(
        self, user_id: UUID, work_date: date, punch_type: PunchType, punched_at: datetime
    ) -> Punch: ...

    async def change_time(self, punch_id: UUID, punched_at: datetime) -> None: ...

    async def remove(self, punch_id: UUID) -> None: ...
