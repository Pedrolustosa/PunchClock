from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from punch_clock.modules.absences.domain.absence_kind import AbsenceKind
from punch_clock.modules.absences.domain.exceptions import (
    AbsenceEndBeforeStartError,
    AbsenceNoteTooLongError,
    AbsencePeriodTooLongError,
)

MAX_ABSENCE_DAYS = 60
MAX_NOTE_LENGTH = 200
RANGE_DAYS = 365


@dataclass(frozen=True, slots=True)
class Absence:
    id: UUID
    user_id: UUID
    kind: AbsenceKind
    start_date: date
    end_date: date
    note: str | None
    created_by: UUID
    created_at: datetime

    def __post_init__(self) -> None:
        if self.end_date < self.start_date:
            raise AbsenceEndBeforeStartError()
        if self.total_days > MAX_ABSENCE_DAYS:
            raise AbsencePeriodTooLongError(MAX_ABSENCE_DAYS)
        if self.note is not None and (
            not self.note or self.note != self.note.strip() or len(self.note) > MAX_NOTE_LENGTH
        ):
            raise AbsenceNoteTooLongError(MAX_NOTE_LENGTH)

    @property
    def total_days(self) -> int:
        return (self.end_date - self.start_date).days + 1

    def covers(self, day: date) -> bool:
        return self.start_date <= day <= self.end_date
