from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class AuthenticatedUser:
    user_id: UUID
    email: str
    full_name: str
    roles: tuple[str, ...]
