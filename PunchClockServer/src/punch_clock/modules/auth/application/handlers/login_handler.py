import hashlib

from punch_clock.modules.auth.application.commands.login_command import LoginCommand
from punch_clock.modules.auth.application.ports.attempt_limiter import AttemptLimiter
from punch_clock.modules.auth.application.ports.password_hasher import PasswordHasher
from punch_clock.modules.auth.application.ports.refresh_token_repository import (
    RefreshTokenRepository,
)
from punch_clock.modules.auth.application.ports.token_service import TokenService
from punch_clock.modules.auth.application.responses.auth_response import AuthResponse
from punch_clock.modules.auth.application.sessions import issue_session
from punch_clock.modules.auth.domain.exceptions import (
    InvalidCredentialsError,
    RegistrationPendingError,
    RegistrationRejectedError,
    TooManyLoginAttemptsError,
)
from punch_clock.modules.auth.domain.login_failure_reason import LoginFailureReason
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.registration_status import RegistrationStatus
from punch_clock.modules.users.domain.user import User
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.unit_of_work import UnitOfWork

EMAIL_HASH_LENGTH = 16


def email_key(email: str) -> str:
    return f"login:email:{hashlib.sha256(email.encode()).hexdigest()}"


def address_key(address: str) -> str:
    return f"login:address:{address}"


def email_hash(email: str) -> str:
    return hashlib.sha256(email.encode()).hexdigest()[:EMAIL_HASH_LENGTH]


def failure_reason(user: User | None, valid: bool) -> LoginFailureReason:
    if user is None or not valid:
        return LoginFailureReason.INVALID_CREDENTIALS
    if user.registration_status == RegistrationStatus.PENDING:
        return LoginFailureReason.PENDING
    if user.registration_status == RegistrationStatus.REJECTED:
        return LoginFailureReason.REJECTED
    return LoginFailureReason.INACTIVE


class LoginHandler:
    def __init__(
        self,
        users: UserRepository,
        hasher: PasswordHasher,
        tokens: TokenService,
        refresh_tokens: RefreshTokenRepository,
        unit_of_work: UnitOfWork,
        email_attempts: AttemptLimiter,
        address_attempts: AttemptLimiter,
        audit: AuditLogger,
    ) -> None:
        self._users = users
        self._hasher = hasher
        self._tokens = tokens
        self._refresh_tokens = refresh_tokens
        self._unit_of_work = unit_of_work
        self._email_attempts = email_attempts
        self._address_attempts = address_attempts
        self._audit = audit

    async def handle(self, command: LoginCommand) -> AuthResponse:
        email = command.email.strip().lower()
        limits = [(self._email_attempts, email_key(email))]
        if command.client_address:
            limits.append((self._address_attempts, address_key(command.client_address)))
        for limiter, key in limits:
            wait = await limiter.retry_after(key)
            if wait is not None:
                raise TooManyLoginAttemptsError(wait)

        user = await self._users.get_by_email(email)
        password_hash = user.password_hash if user else await self._hasher.dummy_hash()
        valid = await self._hasher.verify(command.password, password_hash)
        if user is not None and valid:
            if user.registration_status == RegistrationStatus.PENDING:
                await self._record_failure(user, email, LoginFailureReason.PENDING)
                raise RegistrationPendingError()
            if user.registration_status == RegistrationStatus.REJECTED:
                await self._record_failure(user, email, LoginFailureReason.REJECTED)
                raise RegistrationRejectedError()
        if user is None or not valid or not user.is_active:
            for limiter, key in limits:
                await limiter.record(key)
            await self._record_failure(user, email, failure_reason(user, valid))
            raise InvalidCredentialsError()

        await self._email_attempts.reset(email_key(email))
        response = await issue_session(user, self._tokens, self._refresh_tokens)
        await self._audit.record(
            AuditEvent.of(AuditAction.AUTH_LOGIN_SUCCEEDED, user.id, user.id, user.id)
        )
        await self._unit_of_work.commit()
        return response

    async def _record_failure(
        self, user: User | None, email: str, reason: LoginFailureReason
    ) -> None:
        user_id = user.id if user else None
        await self._audit.record(
            AuditEvent.of(
                AuditAction.AUTH_LOGIN_FAILED,
                user_id,
                user_id,
                user_id,
                {"reason": reason.value, "emailHash": email_hash(email)},
            )
        )
        await self._unit_of_work.commit()
