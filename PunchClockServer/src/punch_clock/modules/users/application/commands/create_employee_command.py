from dataclasses import dataclass
from uuid import UUID

from punch_clock.modules.users.domain.user_role import UserRole


@dataclass(frozen=True, slots=True)
class CreateEmployeeCommand:
    full_name: str
    email: str
    password: str
    roles: tuple[UserRole, ...]
    registration_number: str | None
    job_title: str | None
    department: str | None
    actor_id: UUID | None = None
    manager_id: UUID | None = None
    actor_roles: frozenset[str] = frozenset()
