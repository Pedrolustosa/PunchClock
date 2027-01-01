from collections.abc import AsyncIterator
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import jwt
import pytest
from sqlalchemy import delete, event, select
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

import punch_clock.main
from punch_clock.core.config import get_settings
from punch_clock.core.database import Base, get_session
from punch_clock.core.dependencies import get_password_hasher
from punch_clock.modules.auth.application.handlers.authenticate_handler import (
    AuthenticateHandler,
)
from punch_clock.modules.auth.application.queries.authenticate_query import AuthenticateQuery
from punch_clock.modules.auth.application.refresh_cookie import REFRESH_COOKIE
from punch_clock.modules.auth.domain.exceptions import InvalidAccessTokenError
from punch_clock.modules.auth.infrastructure.jwt_token_service import ALGORITHM, JwtTokenService
from punch_clock.modules.auth.infrastructure.models import RefreshTokenModel
from punch_clock.modules.roles.infrastructure.models import RoleModel
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.modules.users.infrastructure.models import UserModel
from punch_clock.modules.users.infrastructure.user_repository import SqlAlchemyUserRepository
from tests.fakes import FakePasswordHasher, make_settings, make_user

APPLICATION = punch_clock.main.app
SETTINGS = make_settings()
PASSWORD = "Secret123!"
ADMIN = make_user(email="admin@punchclock.dev", full_name="Admin", roles=(UserRole.ADMIN,))
HR = make_user(
    email="hr@punchclock.dev", full_name="Helena", roles=(UserRole.HR, UserRole.EMPLOYEE)
)
ANA = make_user(email="ana@punchclock.dev", full_name="Ana", roles=(UserRole.EMPLOYEE,))
HR_ROUTE = "/api/employees/managers"


@dataclass(frozen=True, slots=True)
class Session:
    access_token: str
    refresh_token: str

    @property
    def bearer(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.access_token}"}

    @property
    def cookie(self) -> dict[str, str]:
        return {"Cookie": f"{REFRESH_COOKIE}={self.refresh_token}"}


@pytest.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    created = create_async_engine(
        "sqlite+aiosqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    async with created.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(created, expire_on_commit=False)
    async with factory() as session:
        session.add_all(RoleModel(id=uuid4(), name=role.value) for role in UserRole)
        await session.flush()
        for user in (ADMIN, HR, ANA):
            await SqlAlchemyUserRepository(session).add(
                replace(user, password_hash=f"hashed:{PASSWORD}")
            )
        await session.commit()
    yield created
    await created.dispose()


@pytest.fixture
def factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest.fixture
async def client(factory: async_sessionmaker[AsyncSession]) -> AsyncIterator[httpx.AsyncClient]:
    async def session() -> AsyncIterator[AsyncSession]:
        async with factory() as opened:
            yield opened

    APPLICATION.dependency_overrides[get_session] = session
    APPLICATION.dependency_overrides[get_password_hasher] = FakePasswordHasher
    APPLICATION.dependency_overrides[get_settings] = lambda: SETTINGS
    transport = httpx.ASGITransport(app=APPLICATION)
    async with httpx.AsyncClient(transport=transport, base_url="https://test") as opened:
        yield opened
    APPLICATION.dependency_overrides.clear()


def claims_of(token: str) -> dict:
    settings = SETTINGS
    return jwt.decode(
        token,
        settings.jwt_secret_key.get_secret_value(),
        algorithms=[ALGORITHM],
        audience=settings.jwt_audience,
    )


def token_for(user: User, **overrides: object) -> str:
    settings = SETTINGS
    now = datetime.now(UTC)
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "name": user.full_name,
        "jti": uuid4().hex,
        "iat": now,
        "exp": now + timedelta(minutes=5),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "role": [role.value for role in user.roles],
        **overrides,
    }
    return jwt.encode(payload, settings.jwt_secret_key.get_secret_value(), algorithm=ALGORITHM)


async def login(client: httpx.AsyncClient, user: User) -> Session:
    response = await client.post(
        "/api/auth/login", json={"email": user.email, "password": PASSWORD}
    )
    assert response.status_code == 200
    refresh_token = response.cookies[REFRESH_COOKIE]
    client.cookies.clear()
    return Session(response.json()["accessToken"], refresh_token)


async def refresh(client: httpx.AsyncClient, session: Session) -> httpx.Response:
    response = await client.post("/api/auth/refresh-token", headers=session.cookie)
    client.cookies.clear()
    return response


async def set_active(client: httpx.AsyncClient, admin: Session, user: User, active: bool) -> None:
    response = await client.put(
        f"/api/employees/{user.id}/active", json={"isActive": active}, headers=admin.bearer
    )
    assert response.status_code == 200


async def stored_user(factory: async_sessionmaker[AsyncSession], user: User) -> User | None:
    async with factory() as session:
        return await SqlAlchemyUserRepository(session).get_for_session(user.id)


async def active_refresh_tokens(factory: async_sessionmaker[AsyncSession], user: User) -> int:
    async with factory() as session:
        result = await session.execute(
            select(RefreshTokenModel).where(
                RefreshTokenModel.user_id == user.id, RefreshTokenModel.revoked_at.is_(None)
            )
        )
        return len(result.scalars().all())


async def test_token_of_an_active_user_is_accepted(client) -> None:
    ana = await login(client, ANA)

    response = await client.get("/api/users/me", headers=ana.bearer)

    assert response.status_code == 200
    assert claims_of(ana.access_token)["sv"] == 0


async def test_deactivated_user_loses_the_old_token_even_after_reactivation(
    client, factory
) -> None:
    admin = await login(client, ADMIN)
    ana = await login(client, ANA)

    await set_active(client, admin, ANA, False)
    after_deactivation = await client.get("/api/users/me", headers=ana.bearer)
    await set_active(client, admin, ANA, True)
    after_reactivation = await client.get("/api/users/me", headers=ana.bearer)

    assert after_deactivation.status_code == 401
    assert after_deactivation.headers["content-type"].startswith("application/problem+json")
    assert after_deactivation.json()["detail"] == "Invalid or expired access token."
    assert after_reactivation.status_code == 401
    assert (await stored_user(factory, ANA)).session_version == 1
    assert (await client.get("/api/users/me", headers=(await login(client, ANA)).bearer)).is_success


async def test_deactivation_revokes_every_refresh_token(client, factory) -> None:
    admin = await login(client, ADMIN)
    phone = await login(client, ANA)
    laptop = await login(client, ANA)

    await set_active(client, admin, ANA, False)

    assert await active_refresh_tokens(factory, ANA) == 0
    assert (await refresh(client, phone)).status_code == 401
    assert (await refresh(client, laptop)).status_code == 401


async def test_removed_role_stops_working_with_the_old_token(client, factory) -> None:
    admin = await login(client, ADMIN)
    helena = await login(client, HR)
    assert (await client.get(HR_ROUTE, headers=helena.bearer)).status_code == 200

    removed = await client.delete(f"/api/users/{HR.id}/roles/HR", headers=admin.bearer)
    old_token = await client.get(HR_ROUTE, headers=helena.bearer)
    renewed = await refresh(client, helena)
    renewed_session = Session(renewed.json()["accessToken"], "")

    assert removed.status_code == 200
    assert old_token.status_code == 401
    assert renewed.status_code == 200
    assert claims_of(renewed_session.access_token)["role"] == ["Employee"]
    assert claims_of(renewed_session.access_token)["sv"] == 1
    assert (await client.get(HR_ROUTE, headers=renewed_session.bearer)).status_code == 403
    assert (await client.get("/api/users/me", headers=renewed_session.bearer)).status_code == 200


async def test_added_role_works_after_renewal_without_a_new_login(client) -> None:
    admin = await login(client, ADMIN)
    ana = await login(client, ANA)
    assert (await client.get(HR_ROUTE, headers=ana.bearer)).status_code == 403

    assigned = await client.post(
        f"/api/users/{ANA.id}/roles", json={"role": "HR"}, headers=admin.bearer
    )
    renewed = await refresh(client, ana)
    token = renewed.json()["accessToken"]

    assert assigned.status_code == 200
    assert (await client.get(HR_ROUTE, headers=ana.bearer)).status_code == 401
    assert renewed.status_code == 200
    assert sorted(claims_of(token)["role"]) == ["Employee", "HR"]
    assert claims_of(token)["sv"] == 1
    assert (await client.get(HR_ROUTE, headers={"Authorization": f"Bearer {token}"})).is_success


async def test_access_checks_use_roles_from_the_database(client) -> None:
    forged = token_for(replace(ANA, roles=(UserRole.ADMIN,)), sv=0)

    response = await client.get(HR_ROUTE, headers={"Authorization": f"Bearer {forged}"})

    assert response.status_code == 403


async def test_employee_edit_that_changes_roles_bumps_the_version(client, factory) -> None:
    admin = await login(client, ADMIN)
    ana = await login(client, ANA)
    body = {"fullName": ANA.full_name, "email": ANA.email, "roles": ["Employee", "Manager"]}

    response = await client.put(f"/api/employees/{ANA.id}", json=body, headers=admin.bearer)

    assert response.status_code == 200
    assert (await stored_user(factory, ANA)).session_version == 1
    assert (await client.get("/api/users/me", headers=ana.bearer)).status_code == 401
    assert (await refresh(client, ana)).status_code == 200


async def test_employee_edit_without_role_change_keeps_the_session(client, factory) -> None:
    admin = await login(client, ADMIN)
    ana = await login(client, ANA)
    body = {"fullName": "Ana Souza", "email": ANA.email, "roles": ["Employee"]}

    response = await client.put(f"/api/employees/{ANA.id}", json=body, headers=admin.bearer)

    assert response.status_code == 200
    assert (await stored_user(factory, ANA)).session_version == 0
    assert (await client.get("/api/users/me", headers=ana.bearer)).status_code == 200


@pytest.mark.parametrize(
    ("stored_version", "claims", "status"),
    [
        (0, {"sv": 0}, 200),
        (0, {"sv": 1}, 401),
        (2, {"sv": 1}, 401),
        (0, {}, 200),
        (1, {}, 401),
        (0, {"sv": "0"}, 401),
        (0, {"sv": True}, 401),
    ],
)
async def test_session_version_must_match(client, factory, stored_version, claims, status) -> None:
    async with factory() as session:
        model = await session.get(UserModel, ANA.id)
        model.session_version = stored_version
        await session.commit()

    response = await client.get(
        "/api/users/me", headers={"Authorization": f"Bearer {token_for(ANA, **claims)}"}
    )

    assert response.status_code == status


async def test_deleted_user_is_refused(client, factory) -> None:
    ana = await login(client, ANA)
    async with factory() as session:
        await session.execute(delete(UserModel).where(UserModel.id == ANA.id))
        await session.commit()

    response = await client.get("/api/users/me", headers=ana.bearer)

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired access token."


async def test_own_password_change_revokes_only_the_other_sessions(client, factory) -> None:
    current = await login(client, ANA)
    other = await login(client, ANA)
    body = {"fullName": ANA.full_name, "currentPassword": PASSWORD, "newPassword": "Another456!"}

    changed = await client.put(
        "/api/users/me", json=body, headers={**current.bearer, **current.cookie}
    )

    assert changed.status_code == 200
    assert (await stored_user(factory, ANA)).session_version == 0
    assert (await client.get("/api/users/me", headers=current.bearer)).status_code == 200
    assert (await client.get("/api/users/me", headers=other.bearer)).status_code == 200
    assert (await refresh(client, other)).status_code == 401
    assert (await refresh(client, current)).status_code == 200


async def test_password_change_without_a_known_session_revokes_every_refresh_token(
    client, factory
) -> None:
    current = await login(client, ANA)
    stranger = await login(client, HR)
    body = {"fullName": ANA.full_name, "currentPassword": PASSWORD, "newPassword": "Another456!"}

    changed = await client.put(
        "/api/users/me", json=body, headers={**current.bearer, **stranger.cookie}
    )

    assert changed.status_code == 200
    assert await active_refresh_tokens(factory, ANA) == 0
    assert await active_refresh_tokens(factory, HR) == 1
    assert (await client.get("/api/users/me", headers=current.bearer)).status_code == 200


async def test_profile_update_without_password_keeps_every_session(client, factory) -> None:
    current = await login(client, ANA)
    await login(client, ANA)

    changed = await client.put(
        "/api/users/me", json={"fullName": "Ana Souza"}, headers=current.bearer
    )

    assert changed.status_code == 200
    assert await active_refresh_tokens(factory, ANA) == 2


async def test_refresh_after_deactivation_is_refused(client) -> None:
    admin = await login(client, ADMIN)
    ana = await login(client, ANA)
    await set_active(client, admin, ANA, False)

    response = await refresh(client, ana)

    assert response.status_code == 401


async def test_authentication_adds_a_single_query_to_a_request(client, engine) -> None:
    ana = await login(client, ANA)
    statements: list[str] = []

    def record(conn, cursor, statement, parameters, context, executemany) -> None:
        statements.append(statement)

    event.listen(engine.sync_engine, "before_cursor_execute", record)
    try:
        response = await client.get("/api/users/me", headers=ana.bearer)
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", record)

    authentication = [statement for statement in statements if "JOIN user_roles" in statement]
    assert response.status_code == 200
    assert authentication == statements[:1]


async def test_authenticate_handler_reads_user_and_roles_in_one_query(engine, factory) -> None:
    statements: list[str] = []

    def record(conn, cursor, statement, parameters, context, executemany) -> None:
        statements.append(statement)

    tokens = JwtTokenService(SETTINGS)
    async with factory() as session:
        handler = AuthenticateHandler(SqlAlchemyUserRepository(session), tokens)
        event.listen(engine.sync_engine, "before_cursor_execute", record)
        try:
            user = await handler.handle(AuthenticateQuery(tokens.create_access_token(HR)))
        finally:
            event.remove(engine.sync_engine, "before_cursor_execute", record)

    assert len(statements) == 1
    assert user.user_id == HR.id
    assert sorted(user.roles) == ["Employee", "HR"]


async def test_authenticate_handler_rejects_an_invalid_token(factory) -> None:
    async with factory() as session:
        handler = AuthenticateHandler(SqlAlchemyUserRepository(session), JwtTokenService(SETTINGS))
        with pytest.raises(InvalidAccessTokenError):
            await handler.handle(AuthenticateQuery("not-a-token"))
