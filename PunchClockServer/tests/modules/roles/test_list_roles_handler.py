from punch_clock.modules.roles.application.dtos.role_dto import RoleDto
from punch_clock.modules.roles.application.handlers.list_roles_handler import ListRolesHandler
from punch_clock.modules.roles.application.queries.list_roles_query import ListRolesQuery
from punch_clock.modules.roles.infrastructure.role_repository import SqlAlchemyRoleRepository
from punch_clock.modules.users.domain.user_role import UserRole
from tests.sql_database import sql_session


async def test_lists_every_role_by_name() -> None:
    async with sql_session() as session:
        repository = SqlAlchemyRoleRepository(session)
        expected = [RoleDto(id=role.id, name=role.name) for role in await repository.list_all()]

        roles = await ListRolesHandler(repository).handle(ListRolesQuery())

    assert roles == expected
    assert [role.name for role in roles] == sorted(role.value for role in UserRole)
