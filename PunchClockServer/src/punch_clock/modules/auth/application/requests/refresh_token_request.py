from pydantic import Field

from punch_clock.shared.schemas import CamelModel


class RefreshTokenRequest(CamelModel):
    refresh_token: str = Field(min_length=1)
