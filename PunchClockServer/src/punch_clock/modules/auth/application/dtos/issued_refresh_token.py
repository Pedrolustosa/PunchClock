from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class IssuedRefreshToken:
    token: str
    token_hash: str
    expires_at: datetime
