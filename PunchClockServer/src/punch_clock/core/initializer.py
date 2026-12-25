import asyncio
from datetime import UTC, datetime
from uuid import uuid4

from alembic import command
from alembic.config import Config

from punch_clock.core.config import SERVER_ROOT, Settings
from punch_clock.core.database import get_session_factory
from punch_clock.modules.auth.infrastructure.argon2_password_hasher import Argon2PasswordHasher
from punch_clock.modules.roles.application.ports.role_repository import RoleRepository
from punch_clock.modules.roles.domain.role import Role
from punch_clock.modules.roles.infrastructure.role_repository import SqlAlchemyRoleRepository
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.modules.users.infrastructure.user_repository import SqlAlchemyUserRepository


def upgrade_schema() -> None:
    config = Config(str(SERVER_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(SERVER_ROOT / "migrations"))
    command.upgrade(config, "head")


async def seed_roles(roles: RoleRepository) -> list[str]:
    created: list[str] = []
    for user_role in UserRole:
        if await roles.get_by_name(user_role.value) is None:
            await roles.add(Role(id=uuid4(), name=user_role.value))
            created.append(user_role.value)
    return created


async def initialize_database(settings: Settings) -> None:
    await asyncio.to_thread(upgrade_schema)

    async with get_session_factory()() as session:
        roles = SqlAlchemyRoleRepository(session)
        users = SqlAlchemyUserRepository(session)

        await seed_roles(roles)

        admin_email = settings.seed_admin_email.strip().lower()
        if await users.get_by_email(admin_email) is None:
            hasher = Argon2PasswordHasher()
            await users.add(
                User(
                    id=uuid4(),
                    full_name=settings.seed_admin_full_name,
                    email=admin_email,
                    phone_number=None,
                    password_hash=await hasher.hash(settings.seed_admin_password),
                    roles=(UserRole.ADMIN,),
                    created_at=datetime.now(UTC),
                )
            )

        await session.commit()
