from typing import Annotated

from pydantic import StringConstraints, field_validator

from punch_clock.shared.schemas import CamelModel
from punch_clock.shared.text import normalize_optional

MAX_REASON_LENGTH = 200

Reason = Annotated[str, StringConstraints(strip_whitespace=True, max_length=MAX_REASON_LENGTH)]


class RejectRegistrationRequest(CamelModel):
    reason: Reason | None = None

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str | None) -> str | None:
        return normalize_optional(value)
