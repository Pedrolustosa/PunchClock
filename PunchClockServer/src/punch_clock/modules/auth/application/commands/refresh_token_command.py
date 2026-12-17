from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RefreshTokenCommand:
    refresh_token: str
