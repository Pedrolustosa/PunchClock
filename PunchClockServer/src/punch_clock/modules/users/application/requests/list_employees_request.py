from uuid import UUID

from pydantic import Field, field_validator

from punch_clock.modules.users.domain.employee_status import EmployeeStatus
from punch_clock.modules.users.domain.registration_status import RegistrationStatus
from punch_clock.shared.schemas import CamelModel
from punch_clock.shared.text import normalize_optional


class ListEmployeesRequest(CamelModel):
    search: str | None = Field(default=None, max_length=100)
    status: EmployeeStatus = EmployeeStatus.ALL
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=10, ge=1, le=100)
    manager_id: UUID | None = None
    registration_status: RegistrationStatus | None = None
    include_anonymized: bool = False

    @field_validator("search")
    @classmethod
    def normalize_search(cls, value: str | None) -> str | None:
        return normalize_optional(value)
