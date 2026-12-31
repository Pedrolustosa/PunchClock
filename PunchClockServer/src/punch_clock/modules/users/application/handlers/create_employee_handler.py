from uuid import uuid4

from punch_clock.modules.auth.application.ports.password_hasher import PasswordHasher
from punch_clock.modules.roles.application.ports.role_repository import RoleRepository
from punch_clock.modules.users.application.commands.create_employee_command import (
    CreateEmployeeCommand,
)
from punch_clock.modules.users.application.dtos.employee_dto import EmployeeDto
from punch_clock.modules.users.application.employee_rules import (
    ensure_can_set_roles,
    ensure_roles_exist,
    ensure_unique_identity,
    resolve_manager,
)
from punch_clock.modules.users.application.mappers import to_employee_dto
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.user import User
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.clock import Clock
from punch_clock.shared.unit_of_work import UnitOfWork


class CreateEmployeeHandler:
    def __init__(
        self,
        users: UserRepository,
        roles: RoleRepository,
        hasher: PasswordHasher,
        clock: Clock,
        unit_of_work: UnitOfWork,
        audit: AuditLogger,
    ) -> None:
        self._users = users
        self._roles = roles
        self._hasher = hasher
        self._clock = clock
        self._unit_of_work = unit_of_work
        self._audit = audit

    async def handle(self, command: CreateEmployeeCommand) -> EmployeeDto:
        ensure_can_set_roles(command.actor_roles, (), command.roles)
        email = command.email.strip().lower()
        await ensure_unique_identity(self._users, email, command.registration_number)
        await ensure_roles_exist(self._roles, command.roles)
        manager = await resolve_manager(self._users, None, command.manager_id)

        user = User(
            id=uuid4(),
            full_name=command.full_name.strip(),
            email=email,
            phone_number=None,
            password_hash=await self._hasher.hash(command.password),
            roles=command.roles,
            created_at=self._clock.now(),
            is_active=True,
            registration_number=command.registration_number,
            job_title=command.job_title,
            department=command.department,
            manager_id=manager.id if manager else None,
        )
        await self._users.add(user)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.EMPLOYEE_CREATED,
                user.id,
                command.actor_id,
                user.id,
                {
                    "email": user.email,
                    "roles": sorted(role.value for role in user.roles),
                    "registrationNumber": user.registration_number,
                    "jobTitle": user.job_title,
                    "department": user.department,
                    **({"manager": manager.full_name} if manager else {}),
                },
            )
        )
        await self._unit_of_work.commit()
        return to_employee_dto(user, manager.full_name if manager else None)
