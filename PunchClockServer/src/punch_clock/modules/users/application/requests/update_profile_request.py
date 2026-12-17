from pydantic import Field, field_validator

from punch_clock.shared.schemas import CamelModel
from punch_clock.shared.validators import validate_password_strength, validate_phone_number


class UpdateProfileRequest(CamelModel):
    full_name: str = Field(min_length=1, max_length=150)
    phone_number: str | None = Field(default=None, max_length=30)
    current_password: str | None = None
    new_password: str | None = Field(default=None, min_length=8)

    @field_validator("phone_number")
    @classmethod
    def check_phone_number(cls, value: str | None) -> str | None:
        return validate_phone_number(value)

    @field_validator("new_password")
    @classmethod
    def check_new_password(cls, value: str | None) -> str | None:
        return None if value is None else validate_password_strength(value)
