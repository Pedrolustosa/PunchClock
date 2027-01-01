from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi import FastAPI

from punch_clock.core.config import Settings, get_settings
from punch_clock.core.dependencies import (
    get_login_handler,
    get_logout_handler,
    get_refresh_token_handler,
)
from punch_clock.core.errors import register_exception_handlers
from punch_clock.modules.auth.api.router import REFRESH_COOKIE, router
from punch_clock.modules.auth.application.handlers.login_handler import LoginHandler
from punch_clock.modules.auth.application.handlers.logout_handler import LogoutHandler
from punch_clock.modules.auth.application.handlers.refresh_token_handler import (
    RefreshTokenHandler,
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
    make_settings,
    make_user,
    open_limiter,
)

USER = make_user(email="john@punchclock.dev")
CREDENTIALS = {"email": "john@punchclock.dev", "password": "Secret123"}


def build_app(
    refresh_tokens: InMemoryRefreshTokenRepository,
    email_attempts: InMemoryAttemptLimiter | None = None,
    settings: Settings | None = None,
) -> FastAPI:
    configured = settings or make_settings(refresh_cookie_secure=True)
    users = InMemoryUserRepository([USER])
    tokens = FakeTokenService()
    app = FastAPI()
    app.include_router(router)
    register_exception_handlers(app)
    app.dependency_overrides[get_settings] = lambda: configured
    app.dependency_overrides[get_login_handler] = lambda: LoginHandler(
        users,
        FakePasswordHasher(),
        tokens,
        refresh_tokens,
        FakeUnitOfWork(),
        email_attempts or open_limiter(),
        open_limiter(),
        FakeAuditLogger(),
    )
    app.dependency_overrides[get_refresh_token_handler] = lambda: RefreshTokenHandler(
        users, tokens, refresh_tokens, FakeUnitOfWork(), FakeAuditLogger()
    )
    app.dependency_overrides[get_logout_handler] = lambda: LogoutHandler(
        tokens, refresh_tokens, FakeUnitOfWork(), FakeAuditLogger()
    )
    return app


def client_for(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://test")


def refresh_cookie_header(response: httpx.Response) -> str:
    return next(
        value
        for value in response.headers.get_list("set-cookie")
        if value.startswith(f"{REFRESH_COOKIE}=")
    )


def cookie_attributes(header: str) -> set[str]:
    return {part.strip().split("=")[0].lower() for part in header.split(";")[1:]}


async def test_login_sets_an_http_only_cookie_and_hides_the_refresh_token() -> None:
    refresh_tokens = InMemoryRefreshTokenRepository()
    async with client_for(build_app(refresh_tokens)) as client:
        response = await client.post("/api/auth/login", json=CREDENTIALS)

    header = refresh_cookie_header(response).lower()
    assert response.status_code == 200
    assert set(response.json()) == {"accessToken", "user"}
    assert {"httponly", "secure"} <= cookie_attributes(header)
    assert "samesite=strict" in header and "path=/api/auth" in header
    assert response.headers["cache-control"] == "no-store"
    assert len(refresh_tokens.tokens) == 1


@pytest.mark.parametrize("secure", [True, False])
async def test_cookie_secure_flag_follows_the_settings(secure: bool) -> None:
    app = build_app(
        InMemoryRefreshTokenRepository(), settings=make_settings(refresh_cookie_secure=secure)
    )
    async with client_for(app) as client:
        response = await client.post("/api/auth/login", json=CREDENTIALS)

    attributes = cookie_attributes(refresh_cookie_header(response))
    assert response.status_code == 200
    assert "httponly" in attributes
    assert ("secure" in attributes) is secure


async def test_refresh_reads_the_cookie_and_rotates_it() -> None:
    refresh_tokens = InMemoryRefreshTokenRepository()
    async with client_for(build_app(refresh_tokens)) as client:
        login = await client.post("/api/auth/login", json=CREDENTIALS)
        first = login.cookies[REFRESH_COOKIE]
        refreshed = await client.post("/api/auth/refresh-token")

    assert refreshed.status_code == 200
    assert refreshed.cookies[REFRESH_COOKIE] != first
    assert sum(token.revoked_at is None for token in refresh_tokens.tokens.values()) == 1


async def test_refresh_without_cookie_is_unauthorized() -> None:
    async with client_for(build_app(InMemoryRefreshTokenRepository())) as client:
        response = await client.post("/api/auth/refresh-token")

    assert response.status_code == 401
    assert response.headers["content-type"] == "application/problem+json"


async def test_logout_revokes_the_cookie_token_and_clears_it() -> None:
    refresh_tokens = InMemoryRefreshTokenRepository()
    async with client_for(build_app(refresh_tokens)) as client:
        await client.post("/api/auth/login", json=CREDENTIALS)
        logout = await client.post("/api/auth/logout")
        again = await client.post("/api/auth/refresh-token")

    assert logout.status_code == 204
    assert "max-age=0" in refresh_cookie_header(logout).lower()
    assert all(token.revoked_at is not None for token in refresh_tokens.tokens.values())
    assert again.status_code == 401


async def test_logout_without_cookie_is_a_no_op() -> None:
    async with client_for(build_app(InMemoryRefreshTokenRepository())) as client:
        response = await client.post("/api/auth/logout")

    assert response.status_code == 204


async def test_too_many_attempts_answer_429_with_retry_after() -> None:
    limiter = InMemoryAttemptLimiter(
        1, timedelta(minutes=15), FixedClock(datetime(2026, 12, 29, tzinfo=UTC))
    )
    async with client_for(build_app(InMemoryRefreshTokenRepository(), limiter)) as client:
        await client.post("/api/auth/login", json={**CREDENTIALS, "password": "Wrong123"})
        blocked = await client.post("/api/auth/login", json=CREDENTIALS)

    assert blocked.status_code == 429
    assert blocked.headers["retry-after"] == "900"
    assert blocked.json()["detail"] == "Too many sign-in attempts. Try again later."
