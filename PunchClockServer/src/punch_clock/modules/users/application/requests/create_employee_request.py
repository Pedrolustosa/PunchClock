from uuid import UUID

from pydantic import EmailStr, Field, field_validator

from punch_clock.modules.users.application.requests.employee_fields import (
    normalize_detail,
    normalize_registration_number,
)
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.shared.schemas import CamelModel
from punch_clock.shared.validators import validate_password_strength


class CreateEmployeeRequest(CamelModel):
    full_name: str = Field(min_length=1, max_length=150)
    email: EmailStr
    roles: list[UserRole] = Field(min_length=1)
    registration_number: str | None = None
    job_title: str | None = None
    department: str | None = None
    manager_id: UUID | None = None

    @field_validator("full_name")
    @classmethod
    def check_full_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Full name is required.")
        return stripped

    @field_validator("roles")
    @classmethod
    def remove_duplicate_roles(cls, value: list[UserRole]) -> list[UserRole]:
        return list(dict.fromkeys(value))

    @field_validator("registration_number")
    @classmethod
    def check_registration_number(cls, value: str | None) -> str | None:
        return normalize_registration_number(value)

    @field_validator("job_title", "department")
    @classmethod
    def check_detail(cls, value: str | None) -> str | None:
        return normalize_detail(value)

    password: str = Field(min_length=8)

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return validate_password_strength(value)
