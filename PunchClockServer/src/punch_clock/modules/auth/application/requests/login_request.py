from pydantic import EmailStr, Field

from punch_clock.shared.schemas import CamelModel


class LoginRequest(CamelModel):
    email: EmailStr
    password: str = Field(min_length=1)
