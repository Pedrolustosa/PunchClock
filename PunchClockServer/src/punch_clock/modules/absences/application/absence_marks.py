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


class UserAbsenceMark(AbsenceMark, Protocol):
    @property
    def user_id(self) -> UUID: ...


class AbsenceMarkSource(Protocol):
    async def list_overlapping_for_users(
        self, user_ids: Collection[UUID], start: date, end: date
    ) -> Sequence[UserAbsenceMark]: ...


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
