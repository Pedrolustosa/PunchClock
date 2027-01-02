from dataclasses import dataclass
from typing import ClassVar, Protocol
from uuid import UUID

from punch_clock.shared.exceptions import ForbiddenError

ADMIN_ROLE = "Admin"
HR_ROLE = "HR"
SENIOR_MANAGER_ROLE = "SeniorManager"
MANAGER_ROLE = "Manager"


@dataclass(frozen=True, slots=True)
class Actor:
    user_id: UUID
    roles: frozenset[str]

    @property
    def is_admin(self) -> bool:
        return ADMIN_ROLE in self.roles

    @property
    def is_hr(self) -> bool:
        return HR_ROLE in self.roles

    @property
    def has_company_scope(self) -> bool:
        return self.is_admin or self.is_hr

    @property
    def is_senior_manager(self) -> bool:
        return SENIOR_MANAGER_ROLE in self.roles

    @property
    def is_manager(self) -> bool:
        return self.is_senior_manager or MANAGER_ROLE in self.roles


@dataclass(frozen=True, slots=True)
class TeamScope:
    all_users: bool
    user_ids: frozenset[UUID] = frozenset()

    def includes(self, user_id: UUID) -> bool:
        return self.all_users or user_id in self.user_ids

    def restriction(self) -> frozenset[UUID] | None:
        return None if self.all_users else self.user_ids


class NotInTeamError(ForbiddenError):
    code: ClassVar[str] = "team.not_member"

    def __init__(self) -> None:
        super().__init__("The employee is not on your team.")


class TeamAccess(Protocol):
    async def scope(self, actor: Actor) -> TeamScope: ...

    async def ensure_can_access(self, actor: Actor, target_user_id: UUID) -> None: ...
