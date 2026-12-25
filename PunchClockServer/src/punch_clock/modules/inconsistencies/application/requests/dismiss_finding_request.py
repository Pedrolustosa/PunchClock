from datetime import date
from typing import Annotated
from uuid import UUID

from pydantic import StringConstraints, field_validator

from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode
from punch_clock.shared.schemas import CamelModel
from punch_clock.shared.text import normalize_optional

MAX_NOTE_LENGTH = 200

Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=MAX_NOTE_LENGTH)]


class DismissFindingRequest(CamelModel):
    user_id: UUID
    work_date: date
    code: InconsistencyCode
    note: Note | None = None

    @field_validator("note")
    @classmethod
    def normalize_note(cls, value: str | None) -> str | None:
        return normalize_optional(value)
