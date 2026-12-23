from datetime import date
from typing import Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from punch_clock.modules.absences.domain.absence_kind import AbsenceKind
from punch_clock.shared.schemas import CamelModel
from punch_clock.shared.text import normalize_optional


class ListAbsencesParams(CamelModel):
    kind: AbsenceKind | None = None
    user_id: UUID | None = None
    date_from: date | None = None
    date_to: date | None = None
    search: str | None = Field(default=None, max_length=100)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=10, ge=1, le=100)

    @field_validator("search")
    @classmethod
    def normalize_search(cls, value: str | None) -> str | None:
        return normalize_optional(value)

    @model_validator(mode="after")
    def check_range(self) -> Self:
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError("'dateFrom' cannot be after 'dateTo'.")
        return self
