from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.users.domain.exceptions import (
    EmailAlreadyRegisteredError,
    UserNotFoundError,
)
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.modules.users.infrastructure.models import UserModel, UserRoleModel


def to_entity(model: UserModel) -> User:
    role_names = sorted(role.role_name for role in model.roles)
    return User(
        id=model.id,
        full_name=model.full_name,
        email=model.email,
        phone_number=model.phone_number,
        password_hash=model.password_hash,
        roles=tuple(UserRole(name) for name in role_names),
        created_at=model.created_at,
    )


class SqlAlchemyUserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, user_id: UUID) -> User | None:
        model = await self._session.get(UserModel, user_id)
        return to_entity(model) if model else None

    async def get_by_email(self, email: str) -> User | None:
        result = await self._session.execute(select(UserModel).where(UserModel.email == email))
        model = result.scalar_one_or_none()
        return to_entity(model) if model else None

    async def list_all(self) -> list[User]:
        result = await self._session.execute(select(UserModel).order_by(UserModel.full_name))
        return [to_entity(model) for model in result.scalars()]

    async def add(self, user: User) -> None:
        model = UserModel(
            id=user.id,
            full_name=user.full_name,
            email=user.email,
            phone_number=user.phone_number,
            password_hash=user.password_hash,
            created_at=user.created_at,
            roles=[UserRoleModel(user_id=user.id, role_name=role.value) for role in user.roles],
        )
        self._session.add(model)
        try:
            await self._session.flush()
        except IntegrityError as error:
            raise EmailAlreadyRegisteredError() from error

    async def update(self, user: User) -> None:
        model = await self._session.get(UserModel, user.id)
        if model is None:
            raise UserNotFoundError()

        model.full_name = user.full_name
        model.phone_number = user.phone_number
        model.password_hash = user.password_hash

        wanted = {role.value for role in user.roles}
        current = {role.role_name for role in model.roles}
        kept = [role for role in model.roles if role.role_name in wanted]
        added = [UserRoleModel(user_id=user.id, role_name=name) for name in wanted - current]
        model.roles = [*kept, *added]
        await self._session.flush()
