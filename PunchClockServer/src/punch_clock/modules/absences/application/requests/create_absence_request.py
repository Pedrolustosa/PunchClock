from datetime import date
from typing import Annotated, Self
from uuid import UUID

from pydantic import StringConstraints, field_validator, model_validator

from punch_clock.modules.absences.domain.absence import MAX_ABSENCE_DAYS, MAX_NOTE_LENGTH
from punch_clock.modules.absences.domain.absence_kind import AbsenceKind
from punch_clock.shared.schemas import CamelModel
from punch_clock.shared.text import normalize_optional

Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=MAX_NOTE_LENGTH)]


class CreateAbsenceRequest(CamelModel):
    user_id: UUID
    kind: AbsenceKind
    start_date: date
    end_date: date
    note: Note | None = None

    @field_validator("note")
    @classmethod
    def normalize_note(cls, value: str | None) -> str | None:
        return normalize_optional(value)

    @model_validator(mode="after")
    def check_period(self) -> Self:
        if self.end_date < self.start_date:
            raise ValueError("'endDate' cannot be before 'startDate'.")
        if (self.end_date - self.start_date).days + 1 > MAX_ABSENCE_DAYS:
            raise ValueError(f"The period cannot exceed {MAX_ABSENCE_DAYS} days.")
        return self
