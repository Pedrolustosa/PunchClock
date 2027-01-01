from punch_clock.modules.auth.application.commands.logout_command import LogoutCommand
from punch_clock.modules.auth.application.handlers.logout_handler import LogoutHandler
from tests.fakes import (
    FakeAuditLogger,
    FakeTokenService,
    FakeUnitOfWork,
    InMemoryRefreshTokenRepository,
    make_refresh_token,
    make_user,
)


async def test_logout_revokes_an_active_token() -> None:
    user = make_user()
    refresh_tokens = InMemoryRefreshTokenRepository()
    await refresh_tokens.add(make_refresh_token(user, "current"))
    unit_of_work = FakeUnitOfWork()

    await LogoutHandler(FakeTokenService(), refresh_tokens, unit_of_work, FakeAuditLogger()).handle(
        LogoutCommand(refresh_token="current")
    )

    stored = await refresh_tokens.get_by_hash("hash:current")
    assert stored is not None and stored.revoked_at is not None
    assert unit_of_work.commits == 1


async def test_logout_with_unknown_or_revoked_token_does_nothing() -> None:
    user = make_user()
    refresh_tokens = InMemoryRefreshTokenRepository()
    await refresh_tokens.add(make_refresh_token(user, "old", revoked=True))
    unit_of_work = FakeUnitOfWork()
    handler = LogoutHandler(FakeTokenService(), refresh_tokens, unit_of_work, FakeAuditLogger())

    await handler.handle(LogoutCommand(refresh_token="old"))
    await handler.handle(LogoutCommand(refresh_token="missing"))

    assert unit_of_work.commits == 0
