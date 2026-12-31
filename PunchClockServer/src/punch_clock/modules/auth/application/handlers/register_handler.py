from collections.abc import Iterable
from datetime import UTC, datetime
from uuid import uuid4

from punch_clock.modules.auth.application.commands.register_command import RegisterCommand
from punch_clock.modules.auth.application.ports.attempt_limiter import AttemptLimiter
from punch_clock.modules.auth.application.ports.password_hasher import PasswordHasher
from punch_clock.modules.auth.application.responses.registration_response import (
    RegistrationResponse,
)
from punch_clock.modules.auth.domain.exceptions import (
    EmailDomainNotAllowedError,
    SelfRegistrationDisabledError,
    TooManyRegistrationsError,
)
from punch_clock.modules.roles.application.ports.role_repository import RoleRepository
from punch_clock.modules.roles.domain.exceptions import RoleNotFoundError
from punch_clock.modules.users.application.mappers import to_user_dto
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import EmailAlreadyRegisteredError
from punch_clock.modules.users.domain.registration_status import RegistrationStatus
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.text import normalize_optional
from punch_clock.shared.unit_of_work import UnitOfWork

SELF_REGISTRATION_ROLE = UserRole.EMPLOYEE


def email_domain(email: str) -> str:
    return email.rpartition("@")[2]


class RegisterHandler:
    def __init__(
        self,
        users: UserRepository,
        roles: RoleRepository,
        hasher: PasswordHasher,
        unit_of_work: UnitOfWork,
        audit: AuditLogger,
        address_attempts: AttemptLimiter,
        *,
        enabled: bool = False,
        allowed_domains: Iterable[str] = (),
    ) -> None:
        self._users = users
        self._roles = roles
        self._hasher = hasher
        self._unit_of_work = unit_of_work
        self._audit = audit
        self._address_attempts = address_attempts
        self._enabled = enabled
        self._allowed_domains = frozenset(domain.lower() for domain in allowed_domains)

    async def handle(self, command: RegisterCommand) -> RegistrationResponse:
        if not self._enabled:
            raise SelfRegistrationDisabledError()

        if command.client_address:
            key = f"register:address:{command.client_address}"
            wait = await self._address_attempts.retry_after(key)
            if wait is not None:
                raise TooManyRegistrationsError(wait)
            await self._address_attempts.record(key)

        email = command.email.strip().lower()
        if self._allowed_domains and email_domain(email) not in self._allowed_domains:
            raise EmailDomainNotAllowedError()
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
            is_active=False,
            registration_status=RegistrationStatus.PENDING,
        )
        await self._users.add(user)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.AUTH_REGISTERED,
                user.id,
                user.id,
                user.id,
                {
                    "email": user.email,
                    "roles": sorted(role.value for role in user.roles),
                    "registrationStatus": user.registration_status.value,
                },
            )
        )
        await self._unit_of_work.commit()
        return RegistrationResponse(
            **to_user_dto(user).model_dump(), registration_status=user.registration_status
        )
