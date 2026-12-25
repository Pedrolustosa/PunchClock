from collections.abc import Collection
from datetime import date
from typing import Protocol
from uuid import UUID

from punch_clock.modules.absences.domain.absence import Absence
from punch_clock.modules.absences.domain.absence_kind import AbsenceKind


class AbsenceRepository(Protocol):
    async def add(self, absence: Absence) -> None: ...

    async def get_by_id(self, absence_id: UUID) -> Absence | None: ...

    async def delete(self, absence: Absence) -> None: ...

    async def exists_overlap(self, user_id: UUID, start: date, end: date) -> bool: ...

    async def list_overlapping(self, user_id: UUID, start: date, end: date) -> list[Absence]: ...

    async def list_overlapping_for_users(
        self, user_ids: Collection[UUID], start: date, end: date
    ) -> list[Absence]: ...

    async def list_covering_date(self, day: date, user_ids: Collection[UUID]) -> list[Absence]: ...

    async def search(
        self,
        user_id: UUID | None,
        kind: AbsenceKind | None,
        date_from: date | None,
        date_to: date | None,
        search: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[Absence], int]: ...
