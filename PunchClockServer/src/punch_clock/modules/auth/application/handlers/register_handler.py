from datetime import UTC, datetime
from uuid import uuid4

from punch_clock.modules.auth.application.commands.register_command import RegisterCommand
from punch_clock.modules.auth.application.ports.password_hasher import PasswordHasher
from punch_clock.modules.roles.application.ports.role_repository import RoleRepository
from punch_clock.modules.roles.domain.exceptions import RoleNotFoundError
from punch_clock.modules.users.application.dtos.user_dto import UserDto
from punch_clock.modules.users.application.mappers import to_user_dto
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import EmailAlreadyRegisteredError
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.text import normalize_optional
from punch_clock.shared.unit_of_work import UnitOfWork

SELF_REGISTRATION_ROLE = UserRole.USER


class RegisterHandler:
    def __init__(
        self,
        users: UserRepository,
        roles: RoleRepository,
        hasher: PasswordHasher,
        unit_of_work: UnitOfWork,
        audit: AuditLogger,
    ) -> None:
        self._users = users
        self._roles = roles
        self._hasher = hasher
        self._unit_of_work = unit_of_work
        self._audit = audit

    async def handle(self, command: RegisterCommand) -> UserDto:
        email = command.email.strip().lower()
        if await self._users.get_by_email(email) is not None:
            raise EmailAlreadyRegisteredError()
        if await self._roles.get_by_name(SELF_REGISTRATION_ROLE.value) is None:
            raise RoleNotFoundError(SELF_REGISTRATION_ROLE.value)

        user = User(
            id=uuid4(),
            full_name=command.full_name.strip(),
            email=email,
            phone_number=normalize_optional(command.phone_number),
            password_hash=await self._hasher.hash(command.password),
            roles=(SELF_REGISTRATION_ROLE,),
            created_at=datetime.now(UTC),
        )
        await self._users.add(user)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.AUTH_REGISTERED,
                user.id,
                user.id,
                user.id,
                {"email": user.email, "roles": sorted(role.value for role in user.roles)},
            )
        )
        await self._unit_of_work.commit()
        return to_user_dto(user)
