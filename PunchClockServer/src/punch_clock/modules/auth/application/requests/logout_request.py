from pydantic import Field

from punch_clock.shared.schemas import CamelModel


class LogoutRequest(CamelModel):
    refresh_token: str = Field(min_length=1)
