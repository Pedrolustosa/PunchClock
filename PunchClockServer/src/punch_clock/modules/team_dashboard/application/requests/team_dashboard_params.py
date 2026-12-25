from pydantic import Field, field_validator

from punch_clock.shared.schemas import CamelModel
from punch_clock.shared.text import normalize_optional


class TeamDashboardParams(CamelModel):
    department: str | None = Field(default=None, max_length=80)

    @field_validator("department")
    @classmethod
    def normalize_department(cls, value: str | None) -> str | None:
        return normalize_optional(value)
