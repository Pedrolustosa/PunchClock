from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from punch_clock.modules.users.domain.user_role import UserRole


@dataclass(frozen=True, slots=True)
class User:
    id: UUID
    full_name: str
    email: str
    phone_number: str | None
    password_hash: str
    roles: tuple[UserRole, ...]
    created_at: datetime
