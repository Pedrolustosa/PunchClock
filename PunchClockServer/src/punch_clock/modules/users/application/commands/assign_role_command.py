from dataclasses import dataclass
from uuid import UUID

from punch_clock.modules.users.domain.user_role import UserRole


@dataclass(frozen=True, slots=True)
class AssignRoleCommand:
    user_id: UUID
    role: UserRole
