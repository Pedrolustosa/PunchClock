import pytest

from punch_clock.modules.auth.application.commands.login_command import LoginCommand
from punch_clock.modules.auth.application.handlers.login_handler import LoginHandler
from punch_clock.modules.auth.domain.exceptions import InvalidCredentialsError
from tests.fakes import (
    FakePasswordHasher,
    FakeTokenService,
    FakeUnitOfWork,
    InMemoryRefreshTokenRepository,
    InMemoryUserRepository,
    make_user,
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
    assert unit_of_work.commits == 0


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
    assert unit_of_work.commits == 0
