from uuid import UUID

from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.shared.schemas import CamelModel


class UserDto(CamelModel):
    id: UUID
    full_name: str
    email: str
    phone_number: str | None
    roles: list[UserRole]
