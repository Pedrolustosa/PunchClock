from punch_clock.modules.roles.application.dtos.role_dto import RoleDto
from punch_clock.modules.roles.application.ports.role_repository import RoleRepository
from punch_clock.modules.roles.application.queries.list_roles_query import ListRolesQuery


class ListRolesHandler:
    def __init__(self, roles: RoleRepository) -> None:
        self._roles = roles

    async def handle(self, query: ListRolesQuery) -> list[RoleDto]:
        roles = await self._roles.list_all()
        return [RoleDto(id=role.id, name=role.name) for role in roles]
