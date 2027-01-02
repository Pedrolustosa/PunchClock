from punch_clock.modules.users.application.commands.reject_registration_command import (
    RejectRegistrationCommand,
)
from punch_clock.modules.users.application.dtos.employee_dto import EmployeeDto
from punch_clock.modules.users.application.employee_rules import manager_name_of
from punch_clock.modules.users.application.mappers import to_employee_dto
from punch_clock.modules.users.application.ports.session_revoker import SessionRevoker
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.application.requests.reject_registration_request import (
    MAX_REASON_LENGTH,
)
from punch_clock.modules.users.domain.exceptions import (
    RegistrationNotPendingError,
    UserAnonymizedError,
    UserNotFoundError,
)
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger, free_text_summary
from punch_clock.shared.unit_of_work import UnitOfWork


class RejectEmployeeHandler:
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

    async def handle(self, command: RejectRegistrationCommand) -> EmployeeDto:
        user = await self._users.get_by_id(command.employee_id)
        if user is None:
            raise UserNotFoundError()
        if user.is_anonymized:
            raise UserAnonymizedError()
        if not user.is_pending:
            raise RegistrationNotPendingError()

        updated = user.reject_registration()
        await self._users.update(updated)
        await self._users.bump_session_version(user.id)
        await self._sessions.revoke_all(user.id)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.EMPLOYEE_REGISTRATION_REJECTED,
                user.id,
                command.actor.user_id,
                user.id,
                {
                    "email": user.email,
                    **free_text_summary((command.reason or "")[:MAX_REASON_LENGTH]),
                },
            )
        )
        await self._unit_of_work.commit()
        return to_employee_dto(updated, await manager_name_of(self._users, updated))
