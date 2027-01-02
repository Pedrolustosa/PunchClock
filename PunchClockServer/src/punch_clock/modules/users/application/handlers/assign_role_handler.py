from dataclasses import replace

from punch_clock.modules.roles.application.ports.role_repository import RoleRepository
from punch_clock.modules.roles.domain.exceptions import RoleNotFoundError
from punch_clock.modules.users.application.commands.assign_role_command import AssignRoleCommand
from punch_clock.modules.users.application.dtos.user_dto import UserDto
from punch_clock.modules.users.application.mappers import to_user_dto
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import (
    UserAnonymizedError,
    UserNotFoundError,
)
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.unit_of_work import UnitOfWork


class AssignRoleHandler:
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

    async def handle(self, command: AssignRoleCommand) -> UserDto:
        user = await self._users.get_by_id(command.user_id)
        if user is None:
            raise UserNotFoundError()
        if user.is_anonymized:
            raise UserAnonymizedError()
        if await self._roles.get_by_name(command.role.value) is None:
            raise RoleNotFoundError(command.role.value)
        if command.role in user.roles:
            return to_user_dto(user)

        updated = replace(user, roles=(*user.roles, command.role))
        await self._users.update(updated)
        await self._users.bump_session_version(user.id)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.ROLE_ASSIGNED,
                user.id,
                command.actor_id,
                user.id,
                {"role": command.role.value},
            )
        )
        await self._unit_of_work.commit()
        return to_user_dto(updated)
