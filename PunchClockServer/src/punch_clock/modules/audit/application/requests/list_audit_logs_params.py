from datetime import date
from typing import Self

from pydantic import Field, field_validator, model_validator

from punch_clock.modules.audit.application.audit_entity import AuditEntity
from punch_clock.shared.audit import AuditAction
from punch_clock.shared.schemas import CamelModel
from punch_clock.shared.text import normalize_optional


class ListAuditLogsParams(CamelModel):
    date_from: date | None = None
    date_to: date | None = None
    entity_type: AuditEntity | None = None
    action: AuditAction | None = None
    search: str | None = Field(default=None, max_length=100)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)

    @field_validator("search")
    @classmethod
    def normalize_search(cls, value: str | None) -> str | None:
        return normalize_optional(value)

    @model_validator(mode="after")
    def check_range(self) -> Self:
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError("'dateFrom' cannot be after 'dateTo'.")
        return self
