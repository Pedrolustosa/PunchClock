import secrets
from zoneinfo import ZoneInfo

import httpx
import pytest
from fastapi import FastAPI

from punch_clock.core.config import Settings, get_settings
from punch_clock.core.dependencies import get_user_repository
from punch_clock.core.errors import register_exception_handlers
from punch_clock.core.security import get_current_user
from punch_clock.modules.auth.application.dtos.authenticated_user import AuthenticatedUser
from punch_clock.modules.users.api.router import router
from punch_clock.modules.users.application.handlers.get_profile_handler import GetProfileHandler
from punch_clock.modules.users.application.queries.get_profile_query import GetProfileQuery
from punch_clock.modules.users.domain.exceptions import UserNotFoundError
from punch_clock.modules.users.domain.user import User
from tests.fakes import InMemoryUserRepository, make_user

USER_FIELDS = {"id", "fullName", "email", "phoneNumber", "roles"}


def settings(**values: object) -> Settings:
    return Settings(_env_file=None, jwt_secret_key=secrets.token_urlsafe(48), **values)


def build_app(user: User, configured: Settings) -> FastAPI:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_settings] = lambda: configured
    app.dependency_overrides[get_user_repository] = lambda: InMemoryUserRepository([user])
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        roles=tuple(role.value for role in user.roles),
    )
    return app


async def get_me(app: FastAPI) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="https://test") as client:
        return await client.get("/api/users/me")


async def test_handler_returns_the_work_time_zone() -> None:
    user = make_user()
    handler = GetProfileHandler(InMemoryUserRepository([user]), ZoneInfo("Asia/Tokyo"))

    profile = await handler.handle(GetProfileQuery(user_id=user.id))

    assert profile.work_time_zone == "Asia/Tokyo"
    assert profile.email == user.email


async def test_handler_refuses_an_unknown_user() -> None:
    handler = GetProfileHandler(InMemoryUserRepository([]), ZoneInfo("UTC"))

    with pytest.raises(UserNotFoundError):
        await handler.handle(GetProfileQuery(user_id=make_user().id))


async def test_me_returns_the_default_work_time_zone() -> None:
    user = make_user()

    response = await get_me(build_app(user, settings()))

    assert response.status_code == 200
    assert response.json()["workTimeZone"] == "America/Recife"


@pytest.mark.parametrize("zone", ["Asia/Tokyo", "UTC", "America/Sao_Paulo"])
async def test_me_follows_the_configured_work_time_zone(zone: str) -> None:
    user = make_user()

    response = await get_me(build_app(user, settings(work_time_zone=zone)))

    assert response.json()["workTimeZone"] == zone


async def test_me_keeps_the_other_fields() -> None:
    user = make_user(full_name="Ana Lima", email="ana@punchclock.dev")

    body = (await get_me(build_app(user, settings()))).json()

    assert set(body) == USER_FIELDS | {"workTimeZone"}
    assert body["id"] == str(user.id)
    assert body["fullName"] == "Ana Lima"
    assert body["email"] == "ana@punchclock.dev"
    assert body["roles"] == [role.value for role in user.roles]
