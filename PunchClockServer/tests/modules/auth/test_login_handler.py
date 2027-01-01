from datetime import UTC, datetime, timedelta

import pytest

from punch_clock.modules.auth.application.commands.login_command import LoginCommand
from punch_clock.modules.auth.application.handlers.login_handler import LoginHandler
from punch_clock.modules.auth.domain.exceptions import (
    InvalidCredentialsError,
    TooManyLoginAttemptsError,
)
from punch_clock.modules.auth.infrastructure.in_memory_attempt_limiter import (
    InMemoryAttemptLimiter,
)
from tests.fakes import (
    FakeAuditLogger,
    FakePasswordHasher,
    FakeTokenService,
    FakeUnitOfWork,
    FixedClock,
    InMemoryRefreshTokenRepository,
    InMemoryUserRepository,
    make_user,
    open_limiter,
)


def build_handler(
    users: InMemoryUserRepository,
    refresh_tokens: InMemoryRefreshTokenRepository,
    unit_of_work: FakeUnitOfWork,
) -> LoginHandler:
    return LoginHandler(
        users,
        FakePasswordHasher(),
        FakeTokenService(),
        refresh_tokens,
        unit_of_work,
        open_limiter(),
        open_limiter(),
        FakeAuditLogger(),
    )


async def test_login_fails_for_unknown_email() -> None:
    handler = build_handler(
        InMemoryUserRepository(),
        InMemoryRefreshTokenRepository(),
        FakeUnitOfWork(),
    )

    with pytest.raises(InvalidCredentialsError):
        await handler.handle(LoginCommand(email="ghost@punchclock.dev", password="Secret123"))


async def test_login_fails_for_wrong_password() -> None:
    refresh_tokens = InMemoryRefreshTokenRepository()
    unit_of_work = FakeUnitOfWork()
    handler = build_handler(
        InMemoryUserRepository([make_user(password="Secret123")]),
        refresh_tokens,
        unit_of_work,
    )

    with pytest.raises(InvalidCredentialsError):
        await handler.handle(LoginCommand(email="john@punchclock.dev", password="Wrong123"))

    assert refresh_tokens.tokens == {}
    assert unit_of_work.commits == 1


async def test_login_returns_tokens_and_stores_refresh_token() -> None:
    user = make_user(password="Secret123")
    refresh_tokens = InMemoryRefreshTokenRepository()
    unit_of_work = FakeUnitOfWork()
    handler = build_handler(InMemoryUserRepository([user]), refresh_tokens, unit_of_work)

    response = await handler.handle(
        LoginCommand(email=" John@PunchClock.dev ", password="Secret123")
    )

    assert response.access_token == f"access-{user.id}"
    assert response.user.email == user.email
    assert len(refresh_tokens.tokens) == 1
    stored = next(iter(refresh_tokens.tokens.values()))
    assert stored.user_id == user.id
    assert stored.token_hash == f"hash:{response.refresh_token}"
    assert unit_of_work.commits == 1


async def test_login_fails_for_inactive_user_even_with_correct_password() -> None:
    refresh_tokens = InMemoryRefreshTokenRepository()
    unit_of_work = FakeUnitOfWork()
    handler = build_handler(
        InMemoryUserRepository([make_user(password="Secret123", is_active=False)]),
        refresh_tokens,
        unit_of_work,
    )

    with pytest.raises(InvalidCredentialsError) as error:
        await handler.handle(LoginCommand(email="john@punchclock.dev", password="Secret123"))

    assert error.value.message == "Invalid email or password."
    assert refresh_tokens.tokens == {}
    assert unit_of_work.commits == 1


class SpyHasher(FakePasswordHasher):
    def __init__(self) -> None:
        self.verified: list[str] = []

    async def verify(self, password: str, password_hash: str) -> bool:
        self.verified.append(password_hash)
        return await super().verify(password, password_hash)


def limited_handler(
    users: InMemoryUserRepository,
    email_attempts: InMemoryAttemptLimiter,
    address_attempts: InMemoryAttemptLimiter | None = None,
    hasher: FakePasswordHasher | None = None,
) -> LoginHandler:
    return LoginHandler(
        users,
        hasher or FakePasswordHasher(),
        FakeTokenService(),
        InMemoryRefreshTokenRepository(),
        FakeUnitOfWork(),
        email_attempts,
        address_attempts or open_limiter(),
        FakeAuditLogger(),
    )


def limiter(max_attempts: int) -> InMemoryAttemptLimiter:
    return InMemoryAttemptLimiter(
        max_attempts, timedelta(minutes=15), FixedClock(datetime(2026, 12, 29, tzinfo=UTC))
    )


async def test_unknown_email_still_verifies_against_a_dummy_hash() -> None:
    hasher = SpyHasher()
    handler = limited_handler(InMemoryUserRepository(), open_limiter(), hasher=hasher)

    with pytest.raises(InvalidCredentialsError):
        await handler.handle(LoginCommand(email="ghost@punchclock.dev", password="Secret123"))

    assert hasher.verified == [await hasher.dummy_hash()]


async def test_too_many_failures_for_an_email_block_even_the_right_password() -> None:
    user = make_user(email="john@punchclock.dev")
    handler = limited_handler(InMemoryUserRepository([user]), limiter(3))
    for _ in range(3):
        with pytest.raises(InvalidCredentialsError):
            await handler.handle(LoginCommand(email="john@punchclock.dev", password="Wrong123"))

    with pytest.raises(TooManyLoginAttemptsError) as raised:
        await handler.handle(LoginCommand(email=" JOHN@punchclock.dev", password="Secret123"))

    assert raised.value.retry_after_seconds == 900


async def test_success_resets_the_email_counter() -> None:
    user = make_user(email="john@punchclock.dev")
    handler = limited_handler(InMemoryUserRepository([user]), limiter(3))
    for _ in range(2):
        with pytest.raises(InvalidCredentialsError):
            await handler.handle(LoginCommand(email="john@punchclock.dev", password="Wrong123"))
    await handler.handle(LoginCommand(email="john@punchclock.dev", password="Secret123"))

    for _ in range(2):
        with pytest.raises(InvalidCredentialsError):
            await handler.handle(LoginCommand(email="john@punchclock.dev", password="Wrong123"))
    response = await handler.handle(LoginCommand(email="john@punchclock.dev", password="Secret123"))

    assert response.user.email == "john@punchclock.dev"


async def test_failures_from_one_address_across_emails_are_limited() -> None:
    handler = limited_handler(InMemoryUserRepository(), open_limiter(), limiter(2))
    for email in ("a@punchclock.dev", "b@punchclock.dev"):
        with pytest.raises(InvalidCredentialsError):
            await handler.handle(
                LoginCommand(email=email, password="Secret123", client_address="10.0.0.1")
            )

    with pytest.raises(TooManyLoginAttemptsError):
        await handler.handle(
            LoginCommand(email="c@punchclock.dev", password="Secret123", client_address="10.0.0.1")
        )
    with pytest.raises(InvalidCredentialsError):
        await handler.handle(
            LoginCommand(email="c@punchclock.dev", password="Secret123", client_address="10.0.0.2")
        )
