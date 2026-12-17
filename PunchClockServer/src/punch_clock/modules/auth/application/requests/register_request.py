from pydantic import EmailStr, Field, field_validator

from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.shared.schemas import CamelModel
from punch_clock.shared.validators import validate_password_strength, validate_phone_number


class RegisterRequest(CamelModel):
    full_name: str = Field(min_length=1, max_length=150)
    email: EmailStr
    phone_number: str | None = Field(default=None, max_length=30)
    password: str = Field(min_length=8)
    role: UserRole = UserRole.USER

    @field_validator("phone_number")
    @classmethod
    def check_phone_number(cls, value: str | None) -> str | None:
        return validate_phone_number(value)

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return validate_password_strength(value)
