from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class AccessTokenClaims:
    user_id: UUID
    session_version: int
