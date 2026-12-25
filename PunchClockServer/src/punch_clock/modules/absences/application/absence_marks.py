from collections.abc import Collection, Sequence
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


class UserAbsenceMark(AbsenceMark, Protocol):
    @property
    def user_id(self) -> UUID: ...


class AbsenceCoverageSource(Protocol):
    async def list_covering_date(
        self, day: date, user_ids: Collection[UUID]
    ) -> Sequence[UserAbsenceMark]: ...


__all__ = [
    "AbsenceCoverageSource",
    "AbsenceKind",
    "AbsenceMark",
    "AbsenceMarkSource",
    "UserAbsenceMark",
]
