from dataclasses import replace

from punch_clock.modules.users.application.commands.remove_role_command import RemoveRoleCommand
from punch_clock.modules.users.application.dtos.user_dto import UserDto
from punch_clock.modules.users.application.employee_rules import (
    ensure_has_no_active_reports,
    leads_a_team,
)
from punch_clock.modules.users.application.mappers import to_user_dto
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import (
    UserAnonymizedError,
    UserNotFoundError,
)
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.unit_of_work import UnitOfWork


class RemoveRoleHandler:
    def __init__(
        self,
        users: UserRepository,
        unit_of_work: UnitOfWork,
        audit: AuditLogger,
    ) -> None:
        self._users = users
        self._unit_of_work = unit_of_work
        self._audit = audit

    async def handle(self, command: RemoveRoleCommand) -> UserDto:
        user = await self._users.get_by_id(command.user_id)
        if user is None:
            raise UserNotFoundError()
        if user.is_anonymized:
            raise UserAnonymizedError()
        if command.role not in user.roles:
            return to_user_dto(user)
        remaining = tuple(role for role in user.roles if role != command.role)
        if user.is_manager and not leads_a_team(remaining):
            await ensure_has_no_active_reports(self._users, user)

        updated = replace(user, roles=remaining)
        await self._users.update(updated)
        await self._users.bump_session_version(user.id)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.ROLE_REMOVED,
                user.id,
                command.actor_id,
                user.id,
                {"role": command.role.value},
            )
        )
        await self._unit_of_work.commit()
        return to_user_dto(updated)
