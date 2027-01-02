from typing import Any

from punch_clock.modules.roles.application.ports.role_repository import RoleRepository
from punch_clock.modules.users.application.commands.update_employee_command import (
    UpdateEmployeeCommand,
)
from punch_clock.modules.users.application.dtos.employee_dto import EmployeeDto
from punch_clock.modules.users.application.employee_rules import (
    ensure_can_modify_target,
    ensure_can_set_roles,
    ensure_has_no_active_reports,
    ensure_keeps_an_active_admin,
    ensure_roles_exist,
    ensure_unique_identity,
    leads_a_team,
    manager_name_of,
    resolve_manager,
)
from punch_clock.modules.users.application.mappers import to_employee_dto
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import (
    CannotRemoveOwnAdminRoleError,
    UserAnonymizedError,
    UserNotFoundError,
)
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.unit_of_work import UnitOfWork

TRACKED_FIELDS = {
    "fullName": "full_name",
    "email": "email",
    "registrationNumber": "registration_number",
    "jobTitle": "job_title",
    "department": "department",
}


def employee_changes(before: User, after: User) -> dict[str, list[Any]]:
    changes: dict[str, list[Any]] = {}
    for key, attribute in TRACKED_FIELDS.items():
        old, new = getattr(before, attribute), getattr(after, attribute)
        if old != new:
            changes[key] = [old, new]
    old_roles = sorted(role.value for role in before.roles)
    new_roles = sorted(role.value for role in after.roles)
    if old_roles != new_roles:
        changes["roles"] = [old_roles, new_roles]
    return changes


class UpdateEmployeeHandler:
    def __init__(
        self,
        users: UserRepository,
        roles: RoleRepository,
        unit_of_work: UnitOfWork,
        audit: AuditLogger,
    ) -> None:
        self._users = users
        self._roles = roles
        self._unit_of_work = unit_of_work
        self._audit = audit

    async def handle(self, command: UpdateEmployeeCommand) -> EmployeeDto:
        user = await self._users.get_by_id(command.employee_id)
        if user is None:
            raise UserNotFoundError()
        if user.is_anonymized:
            raise UserAnonymizedError()
        ensure_can_modify_target(command.actor_roles, user.roles)

        email = command.email.strip().lower()
        await ensure_unique_identity(self._users, email, command.registration_number, user)
        ensure_can_set_roles(command.actor_roles, user.roles, command.roles)
        await ensure_roles_exist(self._roles, command.roles)

        if user.is_admin and UserRole.ADMIN not in command.roles:
            if user.id == command.actor_id:
                raise CannotRemoveOwnAdminRoleError()
            await ensure_keeps_an_active_admin(self._users, user)

        if user.is_manager and not leads_a_team(command.roles):
            await ensure_has_no_active_reports(self._users, user)

        previous_manager = await manager_name_of(self._users, user)
        manager_name = previous_manager
        manager_id = user.manager_id
        if command.manager_id != user.manager_id:
            manager = await resolve_manager(self._users, user.id, command.manager_id)
            manager_id = manager.id if manager else None
            manager_name = manager.full_name if manager else None

        updated = user.update_profile(
            full_name=command.full_name.strip(),
            email=email,
            roles=command.roles,
            registration_number=command.registration_number,
            job_title=command.job_title,
            department=command.department,
            manager_id=manager_id,
        )
        await self._users.update(updated)
        if set(user.roles) != set(updated.roles):
            await self._users.bump_session_version(user.id)
        changes = employee_changes(user, updated)
        if user.manager_id != updated.manager_id:
            changes["manager"] = [previous_manager, manager_name]
        if changes:
            await self._audit.record(
                AuditEvent.of(
                    AuditAction.EMPLOYEE_UPDATED,
                    user.id,
                    command.actor_id,
                    user.id,
                    {"changes": changes},
                )
            )
        await self._unit_of_work.commit()
        return to_employee_dto(updated, manager_name)
