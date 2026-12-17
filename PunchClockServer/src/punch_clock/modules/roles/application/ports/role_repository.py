from typing import Protocol

from punch_clock.modules.roles.domain.role import Role


class RoleRepository(Protocol):
    async def get_by_name(self, name: str) -> Role | None: ...

    async def list_all(self) -> list[Role]: ...

    async def add(self, role: Role) -> None: ...
