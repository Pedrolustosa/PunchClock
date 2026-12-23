from typing import Annotated

from pydantic import StringConstraints, field_validator

from punch_clock.modules.adjustments.domain.adjustment_request import (
    MAX_DECISION_NOTE_LENGTH,
    MIN_REJECTION_NOTE_LENGTH,
)
from punch_clock.shared.schemas import CamelModel
from punch_clock.shared.text import normalize_optional

OptionalNote = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=MAX_DECISION_NOTE_LENGTH)
]
RequiredNote = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=MIN_REJECTION_NOTE_LENGTH,
        max_length=MAX_DECISION_NOTE_LENGTH,
    ),
]


class ApproveAdjustmentRequest(CamelModel):
    note: OptionalNote | None = None

    @field_validator("note")
    @classmethod
    def normalize_note(cls, value: str | None) -> str | None:
        return normalize_optional(value)


class RejectAdjustmentRequest(CamelModel):
    note: RequiredNote
