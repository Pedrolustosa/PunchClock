from collections.abc import Collection
from datetime import date
from typing import Protocol
from uuid import UUID

from punch_clock.modules.punches.domain.punch import Punch


class PunchRepository(Protocol):
    async def add(self, punch: Punch) -> None: ...

    async def get_by_id(self, punch_id: UUID) -> Punch | None: ...

    async def list_by_ids(self, punch_ids: Collection[UUID]) -> list[Punch]: ...

    async def list_by_user_and_date(self, user_id: UUID, work_date: date) -> list[Punch]: ...

    async def list_by_user_and_period(
        self, user_id: UUID, start_date: date, end_date: date
    ) -> list[Punch]: ...

    async def list_by_users_and_period(
        self, user_ids: Collection[UUID], start_date: date, end_date: date
    ) -> list[Punch]: ...

    async def list_by_date_for_users(
        self, work_date: date, user_ids: Collection[UUID]
    ) -> list[Punch]: ...

    async def get_first_work_date(self, user_id: UUID) -> date | None: ...

    async def get_first_work_dates(self) -> dict[UUID, date]: ...
