from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from punch_clock.shared.exceptions import ForbiddenError

ADMIN_ROLE = "Admin"
MANAGER_ROLE = "Manager"


@dataclass(frozen=True, slots=True)
class Actor:
    user_id: UUID
    roles: frozenset[str]

    @property
    def is_admin(self) -> bool:
        return ADMIN_ROLE in self.roles

    @property
    def is_manager(self) -> bool:
        return MANAGER_ROLE in self.roles


@dataclass(frozen=True, slots=True)
class TeamScope:
    all_users: bool
    user_ids: frozenset[UUID] = frozenset()

    def includes(self, user_id: UUID) -> bool:
        return self.all_users or user_id in self.user_ids

    def restriction(self) -> frozenset[UUID] | None:
        return None if self.all_users else self.user_ids


class NotInTeamError(ForbiddenError):
    def __init__(self) -> None:
        super().__init__("O funcionário não pertence à sua equipe")


class TeamAccess(Protocol):
    async def scope(self, actor: Actor) -> TeamScope: ...

    async def ensure_can_access(self, actor: Actor, target_user_id: UUID) -> None: ...
