from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class LogoutCommand:
    user_id: UUID
    refresh_token: str
