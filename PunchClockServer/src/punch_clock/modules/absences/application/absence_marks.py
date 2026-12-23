from collections.abc import Sequence
from datetime import date
from typing import Protocol
from uuid import UUID

from punch_clock.modules.absences.domain.absence_kind import AbsenceKind


class AbsenceMark(Protocol):
    @property
    def id(self) -> UUID: ...

    @property
    def kind(self) -> AbsenceKind: ...

    @property
    def start_date(self) -> date: ...

    @property
    def end_date(self) -> date: ...


class AbsenceMarkSource(Protocol):
    async def list_overlapping(
        self, user_id: UUID, start: date, end: date
    ) -> Sequence[AbsenceMark]: ...


__all__ = ["AbsenceKind", "AbsenceMark", "AbsenceMarkSource"]
