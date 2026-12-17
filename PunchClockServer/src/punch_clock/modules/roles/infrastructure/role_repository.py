from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.roles.domain.role import Role
from punch_clock.modules.roles.infrastructure.models import RoleModel


def to_entity(model: RoleModel) -> Role:
    return Role(id=model.id, name=model.name)


class SqlAlchemyRoleRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_name(self, name: str) -> Role | None:
        result = await self._session.execute(select(RoleModel).where(RoleModel.name == name))
        model = result.scalar_one_or_none()
        return to_entity(model) if model else None

    async def list_all(self) -> list[Role]:
        result = await self._session.execute(select(RoleModel).order_by(RoleModel.name))
        return [to_entity(model) for model in result.scalars()]

    async def add(self, role: Role) -> None:
        self._session.add(RoleModel(id=role.id, name=role.name))
        await self._session.flush()
