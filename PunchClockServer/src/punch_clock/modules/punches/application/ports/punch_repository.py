from datetime import date
from typing import Protocol
from uuid import UUID

from punch_clock.modules.punches.domain.punch import Punch


class PunchRepository(Protocol):
    async def add(self, punch: Punch) -> None: ...

    async def list_by_user_and_date(self, user_id: UUID, work_date: date) -> list[Punch]: ...
