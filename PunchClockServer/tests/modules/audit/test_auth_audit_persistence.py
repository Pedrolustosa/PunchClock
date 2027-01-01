from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

import punch_clock.main
from punch_clock.core.database import Base, get_session
from punch_clock.core.dependencies import get_password_hasher
from punch_clock.modules.audit.infrastructure.models import AuditLogModel
from punch_clock.modules.auth.application.refresh_cookie import REFRESH_COOKIE
from punch_clock.modules.auth.infrastructure.models import RefreshTokenModel
from punch_clock.modules.roles.infrastructure.models import RoleModel
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.modules.users.infrastructure.user_repository import SqlAlchemyUserRepository
from tests.fakes import FakePasswordHasher, make_user

APPLICATION = punch_clock.main.app
PASSWORD = "Secret123!"
NEW_PASSWORD = "Another456!"
ADMIN = make_user(email="admin@punchclock.dev", full_name="Admin", roles=(UserRole.ADMIN,))
ANA = make_user(email="ana@punchclock.dev", full_name="Ana Lima")
NEW_EVENTS = {
    "Auth.LoginSucceeded",
    "Auth.LoginFailed",
    "Auth.LoggedOut",
    "Auth.RefreshReuseDetected",
    "Profile.Updated",
    "Profile.PasswordChanged",
}


@pytest.fixture
async def factory(tmp_path: Path) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine: AsyncEngine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path.as_posix()}/a.db")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with sessions() as session:
        session.add_all(RoleModel(id=uuid4(), name=role.value) for role in UserRole)
        await session.flush()
        for user in (ADMIN, ANA):
            await SqlAlchemyUserRepository(session).add(
                replace(user, password_hash=f"hashed:{PASSWORD}")
            )
        await session.commit()
    yield sessions
    await engine.dispose()


@pytest.fixture
async def client(factory) -> AsyncIterator[httpx.AsyncClient]:
    async def session() -> AsyncIterator[AsyncSession]:
        async with factory() as opened:
            yield opened

    APPLICATION.dependency_overrides[get_session] = session
    APPLICATION.dependency_overrides[get_password_hasher] = FakePasswordHasher
    transport = httpx.ASGITransport(app=APPLICATION)
    async with httpx.AsyncClient(transport=transport, base_url="https://test") as opened:
        yield opened
    APPLICATION.dependency_overrides.clear()


async def login(client: httpx.AsyncClient, email: str, password: str) -> httpx.Response:
    response = await client.post("/api/auth/login", json={"email": email, "password": password})
    client.cookies.clear()
    return response


def bearer(response: httpx.Response) -> dict[str, str]:
    return {"Authorization": f"Bearer {response.json()['accessToken']}"}


async def stored_logs(factory) -> list[AuditLogModel]:
    async with factory() as session:
        return list(
            await session.scalars(select(AuditLogModel).order_by(AuditLogModel.occurred_at))
        )


async def test_failed_login_is_persisted_although_the_request_fails(client, factory) -> None:
    response = await login(client, ANA.email, "Wrong123!")

    logs = await stored_logs(factory)
    assert response.status_code == 401
    assert [log.action for log in logs] == ["Auth.LoginFailed"]
    assert logs[0].actor_id == ANA.id
    assert logs[0].actor_name == "Ana Lima"


async def test_unknown_email_is_persisted_with_a_null_actor(client, factory) -> None:
    response = await login(client, "ghost@punchclock.dev", PASSWORD)

    logs = await stored_logs(factory)
    assert response.status_code == 401
    assert len(logs) == 1
    assert logs[0].actor_id is None
    assert logs[0].actor_email is None
    assert logs[0].actor_name == "System"
    assert logs[0].subject_user_id is None
    assert "ghost" not in logs[0].details


async def test_listing_and_filters_accept_events_without_actor(client) -> None:
    await login(client, "ghost@punchclock.dev", PASSWORD)
    await login(client, ANA.email, "Wrong123!")
    admin = bearer(await login(client, ADMIN.email, PASSWORD))

    by_action = await client.get(
        "/api/audit-logs", params={"action": "Auth.LoginFailed"}, headers=admin
    )
    by_entity = await client.get("/api/audit-logs", params={"entityType": "Auth"}, headers=admin)
    actions = await client.get("/api/audit-logs/actions", headers=admin)

    assert by_action.status_code == 200
    failed = by_action.json()["items"]
    assert len(failed) == 2
    unknown = next(item for item in failed if item["actorId"] is None)
    assert unknown["actorName"] == "System"
    assert set(unknown["details"]) == {"reason", "emailHash"}
    assert {item["action"] for item in by_entity.json()["items"]} == {
        "Auth.LoginFailed",
        "Auth.LoginSucceeded",
    }
    listed = {(item["action"], item["entityType"]) for item in actions.json()["items"]}
    assert ("Profile.Updated", "Profile") in listed
    assert {action for action, _ in listed} >= NEW_EVENTS


async def test_profile_entity_filter_is_accepted(client) -> None:
    ana = await login(client, ANA.email, PASSWORD)
    await client.put(
        "/api/users/me",
        json={"fullName": "Ana Souza", "phoneNumber": ANA.phone_number},
        headers=bearer(ana),
    )
    admin = bearer(await login(client, ADMIN.email, PASSWORD))

    response = await client.get("/api/audit-logs", params={"entityType": "Profile"}, headers=admin)

    assert response.status_code == 200
    assert [item["details"] for item in response.json()["items"]] == [{"changedFields": ["name"]}]


async def test_full_session_records_every_new_event_without_secrets(client, factory) -> None:
    await login(client, ANA.email, "Wrong123!")
    await login(client, "ghost@punchclock.dev", "TypedPassword9")
    signed_in = await login(client, ANA.email, PASSWORD)
    cookie = {"Cookie": f"{REFRESH_COOKIE}={signed_in.cookies[REFRESH_COOKIE]}"}
    headers = bearer(signed_in)
    await client.put("/api/users/me", json={"fullName": "Ana Souza"}, headers=headers)
    await client.put(
        "/api/users/me",
        json={"fullName": "Ana Souza", "currentPassword": PASSWORD, "newPassword": NEW_PASSWORD},
        headers={**headers, **cookie},
    )
    rotated = await client.post("/api/auth/refresh-token", headers=cookie)
    client.cookies.clear()
    await client.post(
        "/api/auth/logout",
        headers={"Cookie": f"{REFRESH_COOKIE}={rotated.cookies[REFRESH_COOKIE]}"},
    )
    client.cookies.clear()

    async with factory() as session:
        await session.execute(
            update(RefreshTokenModel)
            .where(RefreshTokenModel.revoked_at.is_not(None))
            .values(revoked_at=datetime.now(UTC) - timedelta(minutes=5))
        )
        await session.commit()
    reused = await client.post("/api/auth/refresh-token", headers=cookie)
    logs = await stored_logs(factory)

    assert reused.status_code == 401

    assert {log.action for log in logs} == NEW_EVENTS
    for log in logs:
        text = log.details.lower()
        for secret in ("@", "typedpassword9", PASSWORD.lower(), NEW_PASSWORD.lower(), "hashed:"):
            assert secret not in text, (log.action, log.details)
        assert "ana souza" not in text and "ana lima" not in text
