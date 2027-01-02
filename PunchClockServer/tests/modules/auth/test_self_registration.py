from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi import FastAPI

from punch_clock.core.dependencies import get_register_handler, get_registration_status_handler
from punch_clock.core.errors import register_exception_handlers
from punch_clock.modules.auth.api.router import router
from punch_clock.modules.auth.application.commands.login_command import LoginCommand
from punch_clock.modules.auth.application.commands.refresh_token_command import (
    RefreshTokenCommand,
)
from punch_clock.modules.auth.application.commands.register_command import RegisterCommand
from punch_clock.modules.auth.application.handlers.get_registration_status_handler import (
    GetRegistrationStatusHandler,
)
from punch_clock.modules.auth.application.handlers.login_handler import LoginHandler
from punch_clock.modules.auth.application.handlers.refresh_token_handler import (
    RefreshTokenHandler,
)
from punch_clock.modules.auth.application.handlers.register_handler import RegisterHandler
from punch_clock.modules.auth.domain.exceptions import (
    EmailDomainNotAllowedError,
    InvalidCredentialsError,
    InvalidRefreshTokenError,
    RegistrationPendingError,
    RegistrationRejectedError,
    SelfRegistrationDisabledError,
)
from punch_clock.modules.auth.infrastructure.in_memory_attempt_limiter import (
    InMemoryAttemptLimiter,
)
from punch_clock.modules.users.domain.exceptions import EmailAlreadyRegisteredError
from punch_clock.modules.users.domain.registration_status import RegistrationStatus
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.shared.audit import AuditAction
from punch_clock.shared.exceptions import ForbiddenError
from tests.fakes import (
    FakeAuditLogger,
    FakePasswordHasher,
    FakeTokenService,
    FakeUnitOfWork,
    FixedClock,
    InMemoryRefreshTokenRepository,
    InMemoryRoleRepository,
    InMemoryUserRepository,
    make_refresh_token,
    make_user,
    open_limiter,
)

PASSWORD = "Secret123"


class CountingLimiter(InMemoryAttemptLimiter):
    def __init__(self) -> None:
        super().__init__(10_000, timedelta(minutes=1), FixedClock(datetime.now(UTC)))
        self.recorded = 0
        self.checked = 0

    async def retry_after(self, key: str) -> int | None:
        self.checked += 1
        return await super().retry_after(key)

    async def record(self, key: str) -> None:
        self.recorded += 1
        await super().record(key)


class CountingUserRepository(InMemoryUserRepository):
    def __init__(self) -> None:
        super().__init__()
        self.calls = 0

    async def get_by_email(self, email: str):
        self.calls += 1
        return await super().get_by_email(email)

    async def add(self, user) -> None:
        self.calls += 1
        await super().add(user)


def build_handler(
    users: InMemoryUserRepository | None = None,
    *,
    enabled: bool = True,
    domains: tuple[str, ...] = (),
    audit: FakeAuditLogger | None = None,
    unit_of_work: FakeUnitOfWork | None = None,
    limiter: InMemoryAttemptLimiter | None = None,
) -> RegisterHandler:
    return RegisterHandler(
        users if users is not None else InMemoryUserRepository(),
        InMemoryRoleRepository(),
        FakePasswordHasher(),
        unit_of_work or FakeUnitOfWork(),
        audit or FakeAuditLogger(),
        limiter or open_limiter(),
        enabled=enabled,
        allowed_domains=domains,
    )


def command(email: str = "jane@empresa.com") -> RegisterCommand:
    return RegisterCommand(
        full_name="Jane Roe",
        email=email,
        phone_number=None,
        password=PASSWORD,
        client_address="10.0.0.1",
    )


def login_handler(users: InMemoryUserRepository) -> LoginHandler:
    return LoginHandler(
        users,
        FakePasswordHasher(),
        FakeTokenService(),
        InMemoryRefreshTokenRepository(),
        FakeUnitOfWork(),
        open_limiter(),
        open_limiter(),
        FakeAuditLogger(),
    )


async def test_disabled_registration_is_forbidden_without_touching_storage() -> None:
    users = CountingUserRepository()
    unit_of_work = FakeUnitOfWork()
    limiter = CountingLimiter()
    audit = FakeAuditLogger()
    handler = build_handler(
        users, enabled=False, audit=audit, unit_of_work=unit_of_work, limiter=limiter
    )

    with pytest.raises(SelfRegistrationDisabledError) as error:
        await handler.handle(command())

    assert isinstance(error.value, ForbiddenError)
    assert error.value.message == "Public sign-up is disabled."
    assert users.calls == 0
    assert users.users == {}
    assert (limiter.checked, limiter.recorded) == (0, 0)
    assert audit.events == []
    assert unit_of_work.commits == 0


async def test_registration_is_disabled_by_default() -> None:
    handler = RegisterHandler(
        InMemoryUserRepository(),
        InMemoryRoleRepository(),
        FakePasswordHasher(),
        FakeUnitOfWork(),
        FakeAuditLogger(),
        open_limiter(),
    )

    with pytest.raises(SelfRegistrationDisabledError):
        await handler.handle(command())


async def test_enabled_registration_creates_a_pending_inactive_employee() -> None:
    users = InMemoryUserRepository()
    unit_of_work = FakeUnitOfWork()
    audit = FakeAuditLogger()

    result = await build_handler(users, audit=audit, unit_of_work=unit_of_work).handle(command())

    stored = await users.get_by_email("jane@empresa.com")
    assert stored is not None
    assert stored.roles == (UserRole.EMPLOYEE,)
    assert stored.is_active is False
    assert stored.registration_status == RegistrationStatus.PENDING
    assert result.registration_status == RegistrationStatus.PENDING
    assert "aprovação" in result.message
    assert not hasattr(result, "access_token")
    assert unit_of_work.commits == 1
    event = audit.events[0]
    assert event.action == AuditAction.AUTH_REGISTERED
    assert event.details["registrationStatus"] == "Pending"
    assert PASSWORD not in repr(event.details)


@pytest.mark.parametrize("email", ["jane@empresa.com", "Jane@EMPRESA.com"])
async def test_allowed_domain_is_accepted_case_insensitively(email: str) -> None:
    users = InMemoryUserRepository()

    await build_handler(users, domains=("Empresa.com",)).handle(command(email))

    assert await users.get_by_email("jane@empresa.com") is not None


@pytest.mark.parametrize(
    "email", ["jane@outra-empresa.com", "jane@sub.empresa.com", "jane@empresa.com.br"]
)
async def test_other_domains_are_forbidden(email: str) -> None:
    users = InMemoryUserRepository()
    unit_of_work = FakeUnitOfWork()

    with pytest.raises(EmailDomainNotAllowedError) as error:
        await build_handler(users, domains=("empresa.com",), unit_of_work=unit_of_work).handle(
            command(email)
        )

    assert isinstance(error.value, ForbiddenError)
    assert error.value.message != SelfRegistrationDisabledError().message
    assert users.users == {}
    assert unit_of_work.commits == 0


async def test_empty_domain_list_accepts_any_domain() -> None:
    users = InMemoryUserRepository()

    await build_handler(users).handle(command("jane@qualquer.org"))

    assert len(users.users) == 1


async def test_pending_login_with_right_password_explains_the_wait() -> None:
    pending = make_user(
        password=PASSWORD, is_active=False, registration_status=RegistrationStatus.PENDING
    )

    with pytest.raises(RegistrationPendingError) as error:
        await login_handler(InMemoryUserRepository([pending])).handle(
            LoginCommand(email=pending.email, password=PASSWORD)
        )

    assert isinstance(error.value, ForbiddenError)
    assert error.value.message == "The registration is waiting for HR approval."


async def test_rejected_login_with_right_password_is_refused() -> None:
    rejected = make_user(
        password=PASSWORD, is_active=False, registration_status=RegistrationStatus.REJECTED
    )

    with pytest.raises(RegistrationRejectedError) as error:
        await login_handler(InMemoryUserRepository([rejected])).handle(
            LoginCommand(email=rejected.email, password=PASSWORD)
        )

    assert error.value.message == "The registration was not approved."


@pytest.mark.parametrize("status", [RegistrationStatus.PENDING, RegistrationStatus.REJECTED])
async def test_wrong_password_stays_neutral_for_unapproved_accounts(
    status: RegistrationStatus,
) -> None:
    user = make_user(password=PASSWORD, is_active=False, registration_status=status)

    with pytest.raises(InvalidCredentialsError):
        await login_handler(InMemoryUserRepository([user])).handle(
            LoginCommand(email=user.email, password="Wrong1234")
        )


@pytest.mark.parametrize("status", [RegistrationStatus.PENDING, RegistrationStatus.REJECTED])
async def test_refresh_is_refused_for_unapproved_accounts(status: RegistrationStatus) -> None:
    user = make_user(is_active=False, registration_status=status)
    refresh_tokens = InMemoryRefreshTokenRepository()
    await refresh_tokens.add(make_refresh_token(user, "valid"))
    handler = RefreshTokenHandler(
        InMemoryUserRepository([user]),
        FakeTokenService(),
        refresh_tokens,
        FakeUnitOfWork(),
        FakeAuditLogger(),
    )

    with pytest.raises(InvalidRefreshTokenError):
        await handler.handle(RefreshTokenCommand(refresh_token="valid"))


async def test_rejected_email_stays_taken() -> None:
    rejected = make_user(
        email="jane@empresa.com", is_active=False, registration_status=RegistrationStatus.REJECTED
    )
    users = InMemoryUserRepository([rejected])

    with pytest.raises(EmailAlreadyRegisteredError):
        await build_handler(users).handle(command())

    assert list(users.users.values()) == [rejected]


async def test_approved_account_signs_in_after_approval() -> None:
    pending = make_user(
        password=PASSWORD, is_active=False, registration_status=RegistrationStatus.PENDING
    )
    users = InMemoryUserRepository([pending.approve_registration()])

    response = await login_handler(users).handle(
        LoginCommand(email=pending.email, password=PASSWORD)
    )

    assert response.user.id == pending.id


def build_app(enabled: bool, users: InMemoryUserRepository) -> FastAPI:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_register_handler] = lambda: build_handler(users, enabled=enabled)
    app.dependency_overrides[get_registration_status_handler] = lambda: (
        GetRegistrationStatusHandler(enabled)
    )
    return app


async def call(app: FastAPI, method: str, path: str, **kwargs) -> httpx.Response:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        return await client.request(method, path, **kwargs)


BODY = {"fullName": "Jane Roe", "email": "jane@empresa.com", "password": PASSWORD}


async def test_disabled_endpoint_answers_403_problem_details() -> None:
    users = InMemoryUserRepository()

    response = await call(build_app(False, users), "POST", "/api/auth/register", json=BODY)

    assert response.status_code == 403
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["detail"] == "Public sign-up is disabled."
    assert users.users == {}


async def test_enabled_endpoint_answers_201_without_a_session() -> None:
    response = await call(
        build_app(True, InMemoryUserRepository()), "POST", "/api/auth/register", json=BODY
    )

    body = response.json()
    assert response.status_code == 201
    assert body["registrationStatus"] == "Pending"
    assert "accessToken" not in body
    assert "set-cookie" not in response.headers


@pytest.mark.parametrize("enabled", [True, False])
async def test_registration_status_only_reveals_the_switch(enabled: bool) -> None:
    response = await call(
        build_app(enabled, InMemoryUserRepository()), "GET", "/api/auth/registration-status"
    )

    assert response.status_code == 200
    assert response.json() == {"enabled": enabled}
