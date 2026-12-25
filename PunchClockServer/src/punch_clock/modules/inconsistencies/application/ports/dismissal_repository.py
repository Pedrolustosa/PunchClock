from collections.abc import Collection
from datetime import date
from typing import Protocol
from uuid import UUID

from punch_clock.modules.inconsistencies.domain.dismissal import Dismissal
from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode


class DismissalRepository(Protocol):
    async def add(self, dismissal: Dismissal) -> None: ...

    async def remove(self, dismissal: Dismissal) -> None: ...

    async def get(
        self, user_id: UUID, work_date: date, code: InconsistencyCode
    ) -> Dismissal | None: ...

    async def list_for(
        self, user_ids: Collection[UUID], date_from: date, date_to: date
    ) -> list[Dismissal]: ...
