from dataclasses import dataclass

from punch_clock.modules.users.domain.user_role import UserRole


@dataclass(frozen=True, slots=True)
class RegisterCommand:
    full_name: str
    email: str
    phone_number: str | None
    password: str
    role: UserRole
