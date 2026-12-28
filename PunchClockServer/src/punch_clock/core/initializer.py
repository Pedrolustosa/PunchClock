import asyncio
import logging
from datetime import UTC, datetime
from uuid import uuid4

from alembic import command
from alembic.config import Config

from punch_clock.core.config import SERVER_ROOT, Settings
from punch_clock.core.database import get_session_factory
from punch_clock.modules.auth.application.ports.password_hasher import PasswordHasher
from punch_clock.modules.auth.infrastructure.argon2_password_hasher import Argon2PasswordHasher
from punch_clock.modules.roles.application.ports.role_repository import RoleRepository
from punch_clock.modules.roles.domain.role import Role
from punch_clock.modules.roles.infrastructure.role_repository import SqlAlchemyRoleRepository
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.modules.users.infrastructure.user_repository import SqlAlchemyUserRepository

logger = logging.getLogger(__name__)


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


async def seed_admin(users: UserRepository, hasher: PasswordHasher, settings: Settings) -> bool:
    email = settings.seed_admin_email.strip().lower()
    if await users.get_by_email(email) is not None:
        return False

    if settings.seed_admin_password is None:
        logger.warning("Admin user not created. Set SEED_ADMIN_PASSWORD and restart.")
        return False

    await users.add(
        User(
            id=uuid4(),
            full_name=settings.seed_admin_full_name,
            email=email,
            phone_number=None,
            password_hash=await hasher.hash(settings.seed_admin_password.get_secret_value()),
            roles=(UserRole.ADMIN,),
            created_at=datetime.now(UTC),
        )
    )
    return True


async def initialize_database(settings: Settings) -> None:
    await asyncio.to_thread(upgrade_schema)

    async with get_session_factory()() as session:
        roles = SqlAlchemyRoleRepository(session)
        users = SqlAlchemyUserRepository(session)

        await seed_roles(roles)

        await seed_admin(users, Argon2PasswordHasher(), settings)

        await session.commit()
