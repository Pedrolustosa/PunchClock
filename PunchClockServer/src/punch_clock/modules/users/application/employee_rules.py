from collections.abc import Iterable, Sequence
from uuid import UUID

from punch_clock.modules.roles.application.ports.role_repository import RoleRepository
from punch_clock.modules.roles.domain.exceptions import RoleNotFoundError
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import (
    AdminRoleChangeForbiddenError,
    AdminTargetProtectedError,
    EmailAlreadyRegisteredError,
    LastActiveAdminError,
    ManagerHasReportsError,
    RegistrationNumberAlreadyExistsError,
)
from punch_clock.modules.users.domain.manager_assignment import (
    MAX_MANAGER_CHAIN_DEPTH,
    validate_manager_assignment,
)
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import LEADER_ROLES, UserRole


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


def ensure_can_modify_target(actor_roles: Iterable[str], target_roles: Iterable[UserRole]) -> None:
    if UserRole.ADMIN in set(target_roles) and UserRole.ADMIN.value not in set(actor_roles):
        raise AdminTargetProtectedError()


def ensure_can_set_roles(
    actor_roles: Iterable[str], current: Iterable[UserRole], wanted: Iterable[UserRole]
) -> None:
    if UserRole.ADMIN.value in set(actor_roles):
        return
    before, after = set(current), set(wanted)
    if UserRole.ADMIN in before and before != after:
        raise AdminRoleChangeForbiddenError()
    if UserRole.ADMIN in after and UserRole.ADMIN not in before:
        raise AdminRoleChangeForbiddenError()


def leads_a_team(roles: Iterable[UserRole]) -> bool:
    return any(role in LEADER_ROLES for role in roles)


async def ensure_keeps_an_active_admin(users: UserRepository, user: User) -> None:
    if user.is_active and user.is_admin and await users.count_active_admins() <= 1:
        raise LastActiveAdminError()


async def resolve_manager(
    users: UserRepository, employee_id: UUID | None, manager_id: UUID | None
) -> User | None:
    if manager_id is None:
        return None
    manager = await users.get_by_id(manager_id)
    chain: list[UUID] = []
    if manager is not None and employee_id is not None and manager.id != employee_id:
        chain = await users.get_manager_chain(manager.id, MAX_MANAGER_CHAIN_DEPTH)
    validate_manager_assignment(employee_id, manager, chain)
    return manager


async def ensure_has_no_active_reports(users: UserRepository, user: User) -> None:
    if await users.count_active_reports(user.id) > 0:
        raise ManagerHasReportsError()


async def manager_name_of(users: UserRepository, user: User) -> str | None:
    if user.manager_id is None:
        return None
    manager = await users.get_by_id(user.manager_id)
    return manager.full_name if manager else None


async def manager_names(users: UserRepository, employees: Sequence[User]) -> dict[UUID, str]:
    ids = {user.manager_id for user in employees if user.manager_id is not None}
    if not ids:
        return {}
    return {manager.id: manager.full_name for manager in await users.list_by_ids(ids)}
