from datetime import date
from typing import Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode
from punch_clock.modules.inconsistencies.domain.severity import Severity
from punch_clock.shared.schemas import CamelModel
from punch_clock.shared.text import normalize_optional

MAX_PERIOD_DAYS = 31


class ListFindingsParams(CamelModel):
    date_from: date | None = Field(default=None, alias="from")
    date_to: date | None = Field(default=None, alias="to")
    user_id: UUID | None = None
    department: str | None = Field(default=None, max_length=80)
    severity: Severity | None = None
    code: InconsistencyCode | None = None
    include_dismissed: bool = False
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=100)

    @field_validator("department")
    @classmethod
    def normalize_department(cls, value: str | None) -> str | None:
        return normalize_optional(value)

    @model_validator(mode="after")
    def check_period(self) -> Self:
        if self.date_from is not None and self.date_to is not None:
            if self.date_from > self.date_to:
                raise ValueError("'from' cannot be after 'to'.")
            if (self.date_to - self.date_from).days + 1 > MAX_PERIOD_DAYS:
                raise ValueError(f"The period cannot exceed {MAX_PERIOD_DAYS} days.")
        return self
