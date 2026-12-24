from pydantic import Field, field_validator

from punch_clock.modules.users.domain.employee_status import EmployeeStatus
from punch_clock.shared.schemas import CamelModel
from punch_clock.shared.text import normalize_optional


class ReportFiltersParams(CamelModel):
    status: EmployeeStatus = EmployeeStatus.ALL
    department: str | None = Field(default=None, max_length=100)
    search: str | None = Field(default=None, max_length=100)

    @field_validator("department", "search")
    @classmethod
    def normalize_text(cls, value: str | None) -> str | None:
        return normalize_optional(value)
