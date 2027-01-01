import re
from datetime import UTC, datetime, timedelta

import pytest

from punch_clock.modules.auth.application.commands.login_command import LoginCommand
from punch_clock.modules.auth.application.commands.logout_command import LogoutCommand
from punch_clock.modules.auth.application.commands.refresh_token_command import (
    RefreshTokenCommand,
)
from punch_clock.modules.auth.application.handlers.login_handler import LoginHandler, email_hash
from punch_clock.modules.auth.application.handlers.logout_handler import LogoutHandler
from punch_clock.modules.auth.application.handlers.refresh_token_handler import (
    RefreshTokenHandler,
)
from punch_clock.modules.auth.domain.exceptions import (
    InvalidCredentialsError,
    InvalidRefreshTokenError,
    RegistrationPendingError,
    RegistrationRejectedError,
    TooManyLoginAttemptsError,
)
from punch_clock.modules.auth.infrastructure.in_memory_attempt_limiter import (
    InMemoryAttemptLimiter,
)
from punch_clock.modules.users.application.commands.update_profile_command import (
    UpdateProfileCommand,
)
from punch_clock.modules.users.application.handlers.update_profile_handler import (
    UpdateProfileHandler,
)
from punch_clock.modules.users.domain.registration_status import RegistrationStatus
from punch_clock.modules.users.domain.user import User
from punch_clock.shared.audit import AuditAction
from tests.fakes import (
    FakeAuditLogger,
    FakePasswordHasher,
    FakeSessionRevoker,
    FakeTokenService,
    FakeUnitOfWork,
    FixedClock,
    InMemoryRefreshTokenRepository,
    InMemoryUserRepository,
    make_refresh_token,
    make_user,
    open_limiter,
)
from tests.modules.audit.helpers import only_event, walk

PASSWORD = "Secret123"
JOHN = make_user(email="john@punchclock.dev", password=PASSWORD)
HEX_16 = re.compile(r"^[0-9a-f]{16}$")


class Login:
    def __init__(self, *users: User, email_limit: InMemoryAttemptLimiter | None = None) -> None:
        self.audit = FakeAuditLogger()
        self.unit_of_work = FakeUnitOfWork()
        self.handler = LoginHandler(
            InMemoryUserRepository(list(users)),
            FakePasswordHasher(),
            FakeTokenService(),
            InMemoryRefreshTokenRepository(),
            self.unit_of_work,
            email_limit or open_limiter(),
            open_limiter(),
            self.audit,
        )

    async def attempt(self, email: str, password: str) -> None:
        await self.handler.handle(LoginCommand(email=email, password=password))


async def test_successful_login_records_one_event_by_the_user() -> None:
    login = Login(JOHN)

    await login.attempt(JOHN.email, PASSWORD)

    event = only_event(login.audit, AuditAction.AUTH_LOGIN_SUCCEEDED)
    assert event.actor_id == JOHN.id
    assert event.subject_user_id == JOHN.id
    assert event.details == {}
    assert login.unit_of_work.commits == 1


async def test_wrong_password_records_invalid_credentials_by_the_user() -> None:
    login = Login(JOHN)

    with pytest.raises(InvalidCredentialsError):
        await login.attempt(JOHN.email, "Wrong123")

    event = only_event(login.audit, AuditAction.AUTH_LOGIN_FAILED)
    assert event.actor_id == JOHN.id
    assert event.details == {"reason": "InvalidCredentials", "emailHash": email_hash(JOHN.email)}
    assert login.unit_of_work.commits == 1


async def test_unknown_email_records_a_failure_without_actor() -> None:
    login = Login(JOHN)

    with pytest.raises(InvalidCredentialsError):
        await login.attempt("ghost@punchclock.dev", PASSWORD)

    event = only_event(login.audit, AuditAction.AUTH_LOGIN_FAILED)
    assert event.actor_id is None
    assert event.subject_user_id is None
    assert event.entity_id is None
    assert event.details["reason"] == "InvalidCredentials"
    assert HEX_16.match(event.details["emailHash"])


@pytest.mark.parametrize(
    ("user", "error", "reason"),
    [
        (
            make_user(email="off@punchclock.dev", password=PASSWORD, is_active=False),
            InvalidCredentialsError,
            "Inactive",
        ),
        (
            make_user(
                email="new@punchclock.dev",
                password=PASSWORD,
                is_active=False,
                registration_status=RegistrationStatus.PENDING,
            ),
            RegistrationPendingError,
            "Pending",
        ),
        (
            make_user(
                email="no@punchclock.dev",
                password=PASSWORD,
                is_active=False,
                registration_status=RegistrationStatus.REJECTED,
            ),
            RegistrationRejectedError,
            "Rejected",
        ),
    ],
)
async def test_blocked_accounts_record_the_reason(user, error, reason) -> None:
    login = Login(user)

    with pytest.raises(error):
        await login.attempt(user.email, PASSWORD)

    event = only_event(login.audit, AuditAction.AUTH_LOGIN_FAILED)
    assert event.actor_id == user.id
    assert event.details["reason"] == reason


async def test_inactive_account_with_a_wrong_password_reports_invalid_credentials() -> None:
    user = make_user(email="off@punchclock.dev", password=PASSWORD, is_active=False)
    login = Login(user)

    with pytest.raises(InvalidCredentialsError):
        await login.attempt(user.email, "Wrong123")

    assert only_event(login.audit, AuditAction.AUTH_LOGIN_FAILED).details["reason"] == (
        "InvalidCredentials"
    )


async def test_failed_login_never_stores_the_typed_email_or_password() -> None:
    login = Login(JOHN)
    typed_email = "Secret-Typed@PunchClock.dev"
    typed_password = "TypedPassword9"

    with pytest.raises(InvalidCredentialsError):
        await login.attempt(typed_email, typed_password)
    with pytest.raises(InvalidCredentialsError):
        await login.attempt(f" {JOHN.email.upper()} ", typed_password)

    values = [value.lower() for event in login.audit.events for value in walk(event.details)]
    assert len(login.audit.events) == 2
    assert all("@" not in value for value in values)
    assert all(typed_password.lower() not in value for value in values)
    assert all("secret" not in value and "hashed:" not in value for value in values)
    assert [event.details["emailHash"] for event in login.audit.events] == [
        email_hash(typed_email.lower()),
        email_hash(JOHN.email),
    ]
    assert all(HEX_16.match(event.details["emailHash"]) for event in login.audit.events)


async def test_rate_limited_attempts_are_not_audited() -> None:
    limit = InMemoryAttemptLimiter(1, timedelta(minutes=15), FixedClock(datetime.now(UTC)))
    login = Login(JOHN, email_limit=limit)
    with pytest.raises(InvalidCredentialsError):
        await login.attempt(JOHN.email, "Wrong123")

    for _ in range(3):
        with pytest.raises(TooManyLoginAttemptsError):
            await login.attempt(JOHN.email, PASSWORD)

    assert [event.action for event in login.audit.events] == [AuditAction.AUTH_LOGIN_FAILED]


async def test_logout_records_an_event_by_the_token_owner() -> None:
    refresh_tokens = InMemoryRefreshTokenRepository()
    await refresh_tokens.add(make_refresh_token(JOHN, "current"))
    audit = FakeAuditLogger()
    handler = LogoutHandler(FakeTokenService(), refresh_tokens, FakeUnitOfWork(), audit)

    await handler.handle(LogoutCommand(refresh_token="current"))
    await handler.handle(LogoutCommand(refresh_token="current"))
    await handler.handle(LogoutCommand(refresh_token="missing"))

    event = only_event(audit, AuditAction.AUTH_LOGGED_OUT)
    assert event.actor_id == JOHN.id
    assert event.details == {}


async def test_refresh_reuse_records_an_event_and_revokes_the_family() -> None:
    refresh_tokens = InMemoryRefreshTokenRepository()
    reused = make_refresh_token(JOHN, "reused")
    await refresh_tokens.add(reused.revoke(datetime.now(UTC) - timedelta(minutes=5)))
    await refresh_tokens.add(make_refresh_token(JOHN, "latest"))
    audit = FakeAuditLogger()
    unit_of_work = FakeUnitOfWork()
    handler = RefreshTokenHandler(
        InMemoryUserRepository([JOHN]), FakeTokenService(), refresh_tokens, unit_of_work, audit
    )

    with pytest.raises(InvalidRefreshTokenError):
        await handler.handle(RefreshTokenCommand(refresh_token="reused"))

    event = only_event(audit, AuditAction.AUTH_REFRESH_REUSE_DETECTED)
    assert event.actor_id == JOHN.id
    assert event.details == {}
    assert unit_of_work.commits == 1
    assert all(token.revoked_at is not None for token in refresh_tokens.tokens.values())


async def test_reuse_inside_the_grace_period_is_not_audited() -> None:
    refresh_tokens = InMemoryRefreshTokenRepository()
    await refresh_tokens.add(make_refresh_token(JOHN, "rotated").revoke(datetime.now(UTC)))
    audit = FakeAuditLogger()
    handler = RefreshTokenHandler(
        InMemoryUserRepository([JOHN]), FakeTokenService(), refresh_tokens, FakeUnitOfWork(), audit
    )

    with pytest.raises(InvalidRefreshTokenError):
        await handler.handle(RefreshTokenCommand(refresh_token="rotated"))

    assert audit.events == []


async def test_successful_refresh_is_not_audited() -> None:
    refresh_tokens = InMemoryRefreshTokenRepository()
    await refresh_tokens.add(make_refresh_token(JOHN, "valid"))
    audit = FakeAuditLogger()
    handler = RefreshTokenHandler(
        InMemoryUserRepository([JOHN]), FakeTokenService(), refresh_tokens, FakeUnitOfWork(), audit
    )

    await handler.handle(RefreshTokenCommand(refresh_token="valid"))

    assert audit.events == []


class Profile:
    def __init__(self) -> None:
        self.audit = FakeAuditLogger()
        self.unit_of_work = FakeUnitOfWork()
        self.handler = UpdateProfileHandler(
            InMemoryUserRepository([JOHN]),
            FakePasswordHasher(),
            FakeSessionRevoker(),
            self.unit_of_work,
            self.audit,
        )

    async def save(
        self,
        full_name: str = JOHN.full_name,
        phone_number: str | None = JOHN.phone_number,
        new_password: str | None = None,
    ) -> None:
        await self.handler.handle(
            UpdateProfileCommand(
                user_id=JOHN.id,
                full_name=full_name,
                phone_number=phone_number,
                current_password=PASSWORD if new_password else None,
                new_password=new_password,
            )
        )


async def test_name_change_lists_the_field_without_values() -> None:
    profile = Profile()

    await profile.save(full_name="Johnny Doe")

    event = only_event(profile.audit, AuditAction.PROFILE_UPDATED)
    assert event.actor_id == JOHN.id
    assert event.subject_user_id == JOHN.id
    assert event.details == {"changedFields": ["name"]}
    assert profile.unit_of_work.commits == 1


async def test_name_and_phone_changes_are_both_listed() -> None:
    profile = Profile()

    await profile.save(full_name="Johnny Doe", phone_number="+55 81 98888-0000")

    event = only_event(profile.audit, AuditAction.PROFILE_UPDATED)
    assert event.details == {"changedFields": ["name", "phone"]}
    assert "Johnny" not in list(walk(event.details))


async def test_saving_the_same_profile_records_nothing() -> None:
    profile = Profile()

    await profile.save(full_name=f"  {JOHN.full_name} ")

    assert profile.audit.events == []


async def test_password_change_records_its_own_event_without_secrets() -> None:
    profile = Profile()

    await profile.save(new_password="Another456!")

    event = only_event(profile.audit, AuditAction.PROFILE_PASSWORD_CHANGED)
    assert event.details == {}


async def test_password_and_name_change_record_two_events_and_no_secret() -> None:
    profile = Profile()

    await profile.save(full_name="Johnny Doe", new_password="Another456!")

    assert [(event.action, event.details) for event in profile.audit.events] == [
        (AuditAction.PROFILE_UPDATED, {"changedFields": ["name"]}),
        (AuditAction.PROFILE_PASSWORD_CHANGED, {}),
    ]
    values = [value for event in profile.audit.events for value in walk(event.details)]
    assert all(
        secret not in value
        for value in values
        for secret in ("Another456!", PASSWORD, "hashed:", "password")
    )
