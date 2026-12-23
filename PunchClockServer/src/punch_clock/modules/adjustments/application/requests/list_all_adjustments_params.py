from pydantic import Field, field_validator

from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.shared.schemas import CamelModel
from punch_clock.shared.text import normalize_optional


class ListAllAdjustmentsParams(CamelModel):
    status: AdjustmentStatus | None = None
    search: str | None = Field(default=None, max_length=100)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=10, ge=1, le=100)

    @field_validator("search")
    @classmethod
    def normalize_search(cls, value: str | None) -> str | None:
        return normalize_optional(value)
