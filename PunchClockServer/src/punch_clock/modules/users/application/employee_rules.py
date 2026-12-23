from collections.abc import Iterable

from punch_clock.modules.roles.application.ports.role_repository import RoleRepository
from punch_clock.modules.roles.domain.exceptions import RoleNotFoundError
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import (
    EmailAlreadyRegisteredError,
    LastActiveAdminError,
    RegistrationNumberAlreadyExistsError,
)
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole


async def ensure_unique_identity(
    users: UserRepository,
    email: str,
    registration_number: str | None,
    current: User | None = None,
) -> None:
    same_email = await users.get_by_email(email)
    if same_email is not None and (current is None or same_email.id != current.id):
        raise EmailAlreadyRegisteredError()
    if registration_number is None:
        return
    same_number = await users.get_by_registration_number(registration_number)
    if same_number is not None and (current is None or same_number.id != current.id):
        raise RegistrationNumberAlreadyExistsError()


async def ensure_roles_exist(roles: RoleRepository, wanted: Iterable[UserRole]) -> None:
    for role in wanted:
        if await roles.get_by_name(role.value) is None:
            raise RoleNotFoundError(role.value)


async def ensure_keeps_an_active_admin(users: UserRepository, user: User) -> None:
    if user.is_active and user.is_admin and await users.count_active_admins() <= 1:
        raise LastActiveAdminError()
