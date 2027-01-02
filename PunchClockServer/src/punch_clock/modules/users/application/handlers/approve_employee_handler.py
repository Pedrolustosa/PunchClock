from punch_clock.modules.users.application.commands.approve_registration_command import (
    ApproveRegistrationCommand,
)
from punch_clock.modules.users.application.dtos.employee_dto import EmployeeDto
from punch_clock.modules.users.application.employee_rules import manager_name_of
from punch_clock.modules.users.application.mappers import to_employee_dto
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import (
    RegistrationNotPendingError,
    UserAnonymizedError,
    UserNotFoundError,
)
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.unit_of_work import UnitOfWork


class ApproveEmployeeHandler:
    def __init__(self, users: UserRepository, unit_of_work: UnitOfWork, audit: AuditLogger) -> None:
        self._users = users
        self._unit_of_work = unit_of_work
        self._audit = audit

    async def handle(self, command: ApproveRegistrationCommand) -> EmployeeDto:
        user = await self._users.get_by_id(command.employee_id)
        if user is None:
            raise UserNotFoundError()
        if user.is_anonymized:
            raise UserAnonymizedError()
        if not user.is_pending:
            raise RegistrationNotPendingError()

        updated = user.approve_registration()
        await self._users.update(updated)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.EMPLOYEE_REGISTRATION_APPROVED,
                user.id,
                command.actor.user_id,
                user.id,
                {"email": user.email},
            )
        )
        await self._unit_of_work.commit()
        return to_employee_dto(updated, await manager_name_of(self._users, updated))
