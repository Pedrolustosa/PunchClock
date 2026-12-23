from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from punch_clock.modules.absences.domain.absence_kind import AbsenceKind
from punch_clock.modules.absences.domain.exceptions import InvalidAbsenceError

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
            raise InvalidAbsenceError(
                "The end date cannot be before the start date.", field="endDate"
            )
        if self.total_days > MAX_ABSENCE_DAYS:
            raise InvalidAbsenceError(
                f"The period cannot exceed {MAX_ABSENCE_DAYS} days.", field="endDate"
            )
        if self.note is not None and (
            not self.note or self.note != self.note.strip() or len(self.note) > MAX_NOTE_LENGTH
        ):
            raise InvalidAbsenceError(
                f"The note must have at most {MAX_NOTE_LENGTH} characters.", field="note"
            )

    @property
    def total_days(self) -> int:
        return (self.end_date - self.start_date).days + 1

    def covers(self, day: date) -> bool:
        return self.start_date <= day <= self.end_date
