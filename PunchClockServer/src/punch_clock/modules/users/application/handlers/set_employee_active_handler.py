from punch_clock.modules.users.application.commands.set_employee_active_command import (
    SetEmployeeActiveCommand,
)
from punch_clock.modules.users.application.dtos.employee_dto import EmployeeDto
from punch_clock.modules.users.application.employee_rules import (
    ensure_has_no_active_reports,
    ensure_keeps_an_active_admin,
    manager_name_of,
)
from punch_clock.modules.users.application.mappers import to_employee_dto
from punch_clock.modules.users.application.ports.session_revoker import SessionRevoker
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import (
    CannotDeactivateSelfError,
    RegistrationNotApprovedError,
    UserAnonymizedError,
    UserNotFoundError,
)
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.unit_of_work import UnitOfWork


class SetEmployeeActiveHandler:
    def __init__(
        self,
        users: UserRepository,
        sessions: SessionRevoker,
        unit_of_work: UnitOfWork,
        audit: AuditLogger,
    ) -> None:
        self._users = users
        self._sessions = sessions
        self._unit_of_work = unit_of_work
        self._audit = audit

    async def handle(self, command: SetEmployeeActiveCommand) -> EmployeeDto:
        user = await self._users.get_by_id(command.employee_id)
        if user is None:
            raise UserNotFoundError()
        if user.is_anonymized:
            raise UserAnonymizedError()
        if not user.is_approved:
            raise RegistrationNotApprovedError()
        if not command.is_active and user.id == command.actor_id:
            raise CannotDeactivateSelfError()
        if user.is_active == command.is_active:
            return to_employee_dto(user, await manager_name_of(self._users, user))

        if command.is_active:
            updated = user.activate()
            await self._users.update(updated)
        else:
            await ensure_keeps_an_active_admin(self._users, user)
            await ensure_has_no_active_reports(self._users, user)
            updated = user.deactivate()
            await self._users.update(updated)
            await self._users.bump_session_version(user.id)
            await self._sessions.revoke_all(user.id)

        await self._audit.record(
            AuditEvent.of(
                AuditAction.EMPLOYEE_ACTIVATED
                if command.is_active
                else AuditAction.EMPLOYEE_DEACTIVATED,
                user.id,
                command.actor_id,
                user.id,
            )
        )
        await self._unit_of_work.commit()
        return to_employee_dto(updated, await manager_name_of(self._users, updated))
