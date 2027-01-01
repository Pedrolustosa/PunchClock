from dataclasses import replace
from datetime import datetime, timedelta
from uuid import UUID

import pytest

from punch_clock.modules.auth.application.commands.refresh_token_command import (
    RefreshTokenCommand,
)
from punch_clock.modules.auth.application.handlers.refresh_token_handler import (
    RefreshTokenHandler,
)
from punch_clock.modules.auth.domain.exceptions import InvalidRefreshTokenError
from tests.fakes import (
    FakeAuditLogger,
    FakeTokenService,
    FakeUnitOfWork,
    InMemoryRefreshTokenRepository,
    InMemoryUserRepository,
    make_refresh_token,
    make_user,
)


def build_handler(
    users: InMemoryUserRepository,
    refresh_tokens: InMemoryRefreshTokenRepository,
    unit_of_work: FakeUnitOfWork,
) -> RefreshTokenHandler:
    return RefreshTokenHandler(
        users, FakeTokenService(), refresh_tokens, unit_of_work, FakeAuditLogger()
    )


async def test_refresh_fails_for_unknown_token() -> None:
    handler = build_handler(
        InMemoryUserRepository([make_user()]),
        InMemoryRefreshTokenRepository(),
        FakeUnitOfWork(),
    )

    with pytest.raises(InvalidRefreshTokenError):
        await handler.handle(RefreshTokenCommand(refresh_token="missing"))


async def test_refresh_fails_for_revoked_token() -> None:
    user = make_user()
    refresh_tokens = InMemoryRefreshTokenRepository()
    await refresh_tokens.add(make_refresh_token(user, "old-token", revoked=True))
    unit_of_work = FakeUnitOfWork()
    handler = build_handler(InMemoryUserRepository([user]), refresh_tokens, unit_of_work)

    with pytest.raises(InvalidRefreshTokenError):
        await handler.handle(RefreshTokenCommand(refresh_token="old-token"))

    assert unit_of_work.commits == 0


async def test_refresh_fails_for_expired_token() -> None:
    user = make_user()
    refresh_tokens = InMemoryRefreshTokenRepository()
    await refresh_tokens.add(
        make_refresh_token(user, "old-token", expires_in=timedelta(seconds=-1))
    )
    handler = build_handler(InMemoryUserRepository([user]), refresh_tokens, FakeUnitOfWork())

    with pytest.raises(InvalidRefreshTokenError):
        await handler.handle(RefreshTokenCommand(refresh_token="old-token"))


async def test_refresh_rotates_active_token() -> None:
    user = make_user()
    refresh_tokens = InMemoryRefreshTokenRepository()
    await refresh_tokens.add(make_refresh_token(user, "current-token"))
    unit_of_work = FakeUnitOfWork()
    handler = build_handler(InMemoryUserRepository([user]), refresh_tokens, unit_of_work)

    response = await handler.handle(RefreshTokenCommand(refresh_token="current-token"))

    assert response.refresh_token != "current-token"
    assert response.access_token == f"access-{user.id}"
    old = await refresh_tokens.get_by_hash("hash:current-token")
    new = await refresh_tokens.get_by_hash(f"hash:{response.refresh_token}")
    assert old is not None
    assert old.revoked_at is not None
    assert new is not None
    assert new.revoked_at is None
    assert new.user_id == user.id
    assert unit_of_work.commits == 1


async def test_refresh_fails_for_inactive_user() -> None:
    user = make_user(is_active=False)
    refresh_tokens = InMemoryRefreshTokenRepository()
    await refresh_tokens.add(make_refresh_token(user, "valid"))
    unit_of_work = FakeUnitOfWork()
    handler = build_handler(InMemoryUserRepository([user]), refresh_tokens, unit_of_work)

    with pytest.raises(InvalidRefreshTokenError):
        await handler.handle(RefreshTokenCommand(refresh_token="valid"))

    assert len(refresh_tokens.tokens) == 1
    assert unit_of_work.commits == 0


async def test_reusing_a_token_revoked_long_ago_revokes_every_session() -> None:
    user = make_user()
    refresh_tokens = InMemoryRefreshTokenRepository()
    stolen = make_refresh_token(user, "stolen", revoked=True)
    await refresh_tokens.add(replace(stolen, revoked_at=stolen.revoked_at - timedelta(minutes=5)))
    await refresh_tokens.add(make_refresh_token(user, "current"))
    unit_of_work = FakeUnitOfWork()
    handler = build_handler(InMemoryUserRepository([user]), refresh_tokens, unit_of_work)

    with pytest.raises(InvalidRefreshTokenError):
        await handler.handle(RefreshTokenCommand(refresh_token="stolen"))

    assert all(token.revoked_at is not None for token in refresh_tokens.tokens.values())
    assert unit_of_work.commits == 1


class LosingRaceRepository(InMemoryRefreshTokenRepository):
    async def revoke(self, token_id: UUID, revoked_at: datetime) -> bool:
        return False


async def test_losing_the_rotation_race_issues_no_session() -> None:
    user = make_user()
    refresh_tokens = LosingRaceRepository()
    await refresh_tokens.add(make_refresh_token(user, "current"))
    unit_of_work = FakeUnitOfWork()
    handler = build_handler(InMemoryUserRepository([user]), refresh_tokens, unit_of_work)

    with pytest.raises(InvalidRefreshTokenError):
        await handler.handle(RefreshTokenCommand(refresh_token="current"))

    assert len(refresh_tokens.tokens) == 1
    assert unit_of_work.commits == 0
