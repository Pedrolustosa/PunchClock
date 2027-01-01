import hashlib
from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

import punch_clock.main
from punch_clock.core.config import Settings, get_settings
from punch_clock.core.database import Base, get_session
from punch_clock.core.dependencies import get_clock, get_password_hasher
from punch_clock.modules.auth.application.commands.register_command import RegisterCommand
from punch_clock.modules.auth.application.handlers.login_handler import address_key, email_key
from punch_clock.modules.auth.application.handlers.register_handler import RegisterHandler
from punch_clock.modules.auth.domain.exceptions import TooManyRegistrationsError
from punch_clock.modules.auth.infrastructure.models import AuthAttemptModel
from punch_clock.modules.auth.infrastructure.sql_attempt_limiter import SqlAlchemyAttemptLimiter
from punch_clock.modules.roles.infrastructure.models import RoleModel
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.modules.users.infrastructure.models import UserModel
from punch_clock.modules.users.infrastructure.user_repository import SqlAlchemyUserRepository
from tests.fakes import (
    FakeAuditLogger,
    FakePasswordHasher,
    FakeUnitOfWork,
    FixedClock,
    InMemoryRoleRepository,
    InMemoryUserRepository,
    make_user,
)

APPLICATION = punch_clock.main.app
START = datetime(2026, 12, 31, 12, 0, tzinfo=UTC)
WINDOW = timedelta(minutes=15)
PASSWORD = "Secret123!"
ANA = make_user(email="ana@punchclock.dev", full_name="Ana")
LIMIT_FIELDS = (
    "login_max_attempts_per_email",
    "login_max_attempts_per_address",
    "login_attempt_window_minutes",
)
DEFAULT_LIMITS = get_settings().model_copy(
    update={name: Settings.model_fields[name].default for name in LIMIT_FIELDS}
)


def database_url(path: Path) -> str:
    return f"sqlite+aiosqlite:///{path.as_posix()}"


@pytest.fixture
async def engine(tmp_path: Path) -> AsyncIterator[AsyncEngine]:
    created = create_async_engine(database_url(tmp_path / "attempts.db"))
    async with created.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(created, expire_on_commit=False)
    async with factory() as session:
        session.add_all(RoleModel(id=uuid4(), name=role.value) for role in UserRole)
        await session.flush()
        await SqlAlchemyUserRepository(session).add(
            replace(ANA, password_hash=f"hashed:{PASSWORD}")
        )
        await session.commit()
    yield created
    await created.dispose()


@pytest.fixture
def factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(START)


@pytest.fixture
async def app(factory, clock) -> AsyncIterator[None]:
    async def session() -> AsyncIterator[AsyncSession]:
        async with factory() as opened:
            yield opened

    APPLICATION.dependency_overrides[get_session] = session
    APPLICATION.dependency_overrides[get_password_hasher] = FakePasswordHasher
    APPLICATION.dependency_overrides[get_clock] = lambda: clock
    APPLICATION.dependency_overrides[get_settings] = lambda: DEFAULT_LIMITS
    yield
    APPLICATION.dependency_overrides.clear()


def client_from(address: str) -> httpx.AsyncClient:
    transport = httpx.ASGITransport(app=APPLICATION, client=(address, 50000))
    return httpx.AsyncClient(transport=transport, base_url="https://test")


async def login(address: str, email: str, password: str) -> httpx.Response:
    async with client_from(address) as client:
        return await client.post("/api/auth/login", json={"email": email, "password": password})


async def keys(factory: async_sessionmaker[AsyncSession]) -> list[str]:
    async with factory() as session:
        return list(await session.scalars(select(AuthAttemptModel.key)))


async def count(factory: async_sessionmaker[AsyncSession], key: str) -> int:
    async with factory() as session:
        return await session.scalar(
            select(func.count()).select_from(AuthAttemptModel).where(AuthAttemptModel.key == key)
        )


def hashed(email: str) -> str:
    return f"login:email:{hashlib.sha256(email.encode()).hexdigest()}"


async def test_ten_failures_for_one_email_from_many_addresses_block_the_next_login(app) -> None:
    for index in range(10):
        failed = await login(f"10.0.0.{index}", ANA.email, "Wrong123!")
        assert failed.status_code == 401

    blocked = await login("10.0.1.1", ANA.email, PASSWORD)

    assert blocked.status_code == 429
    assert blocked.headers["retry-after"] == "900"
    assert blocked.headers["content-type"].startswith("application/problem+json")
    assert blocked.json()["detail"] == "Too many sign-in attempts. Try again later."


async def test_nine_failures_still_allow_the_right_password(app) -> None:
    for index in range(9):
        await login(f"10.0.0.{index}", ANA.email, "Wrong123!")

    assert (await login("10.0.1.1", ANA.email, PASSWORD)).status_code == 200


async def test_twenty_failures_from_one_address_block_the_next_login(app) -> None:
    for index in range(20):
        failed = await login("10.9.9.9", f"user{index}@punchclock.dev", "Wrong123!")
        assert failed.status_code == 401

    blocked = await login("10.9.9.9", ANA.email, PASSWORD)
    elsewhere = await login("10.9.9.10", ANA.email, PASSWORD)

    assert blocked.status_code == 429
    assert blocked.headers["retry-after"] == "900"
    assert elsewhere.status_code == 200


async def test_login_works_again_after_the_window(app, clock) -> None:
    for index in range(10):
        await login(f"10.0.0.{index}", ANA.email, "Wrong123!")
    clock.current = START + timedelta(minutes=14, seconds=30)
    still_blocked = await login("10.0.1.1", ANA.email, PASSWORD)

    clock.current = START + WINDOW + timedelta(seconds=1)
    released = await login("10.0.1.1", ANA.email, PASSWORD)

    assert still_blocked.status_code == 429
    assert still_blocked.headers["retry-after"] == "30"
    assert released.status_code == 200


async def test_success_clears_the_email_counter_but_not_the_address_counter(app, factory) -> None:
    for _ in range(4):
        await login("10.0.0.7", ANA.email, "Wrong123!")

    succeeded = await login("10.0.0.7", ANA.email, PASSWORD)

    assert succeeded.status_code == 200
    assert await count(factory, hashed(ANA.email)) == 0
    assert await count(factory, address_key("10.0.0.7")) == 4


async def test_unknown_email_counts_like_a_known_one(app, factory) -> None:
    for index in range(10):
        failed = await login(f"10.0.0.{index}", "ghost@punchclock.dev", "Wrong123!")
        assert failed.status_code == 401

    blocked = await login("10.0.1.1", "ghost@punchclock.dev", "Wrong123!")

    assert blocked.status_code == 429
    assert await count(factory, hashed("ghost@punchclock.dev")) == 10


async def test_the_table_never_stores_the_typed_email(app, factory) -> None:
    await login("10.0.0.1", " ANA@PunchClock.dev ", "Wrong123!")
    await login("10.0.0.1", "Typo.Secret@PunchClock.dev", "Wrong123!")

    stored = await keys(factory)

    assert sorted(stored) == sorted(
        [
            hashed(ANA.email),
            hashed("typo.secret@punchclock.dev"),
            address_key("10.0.0.1"),
            address_key("10.0.0.1"),
        ]
    )
    assert all("ana@" not in key.lower() and "secret" not in key.lower() for key in stored)
    assert email_key(ANA.email) == hashed(ANA.email)


async def test_attempt_is_kept_although_the_login_transaction_is_rolled_back(app, factory) -> None:
    failed = await login("10.0.0.1", ANA.email, "Wrong123!")

    async with factory() as session:
        users = await session.scalar(select(func.count()).select_from(UserModel))

    assert failed.status_code == 401
    assert await count(factory, hashed(ANA.email)) == 1
    assert users == 1


async def test_record_commits_apart_from_an_outer_transaction(factory) -> None:
    limiter = SqlAlchemyAttemptLimiter(factory, 3, WINDOW, FixedClock(START))
    async with factory() as outer:
        outer.add(RoleModel(id=uuid4(), name="Temporary"))
        await outer.flush()
        await outer.rollback()
    await limiter.record("login:address:10.0.0.1")

    async with factory() as session:
        roles = await session.scalar(
            select(func.count()).select_from(RoleModel).where(RoleModel.name == "Temporary")
        )

    assert roles == 0
    assert await count(factory, "login:address:10.0.0.1") == 1


async def test_two_workers_on_the_same_database_share_the_counter(tmp_path, engine) -> None:
    url = database_url(tmp_path / "attempts.db")
    first_engine = create_async_engine(url)
    second_engine = create_async_engine(url)
    clock = FixedClock(START)
    first = SqlAlchemyAttemptLimiter(async_sessionmaker(first_engine), 3, WINDOW, clock)
    second = SqlAlchemyAttemptLimiter(async_sessionmaker(second_engine), 3, WINDOW, clock)
    try:
        await first.record("login:address:10.0.0.1")
        await second.record("login:address:10.0.0.1")
        assert await first.retry_after("login:address:10.0.0.1") is None
        await first.record("login:address:10.0.0.1")

        assert await second.retry_after("login:address:10.0.0.1") == 900
        await second.reset("login:address:10.0.0.1")
        assert await first.retry_after("login:address:10.0.0.1") is None
    finally:
        await first_engine.dispose()
        await second_engine.dispose()


async def test_a_restarted_worker_keeps_the_block(tmp_path, engine) -> None:
    url = database_url(tmp_path / "attempts.db")
    clock = FixedClock(START)
    before = create_async_engine(url)
    limiter = SqlAlchemyAttemptLimiter(async_sessionmaker(before), 2, WINDOW, clock)
    await limiter.record("login:address:10.0.0.1")
    await limiter.record("login:address:10.0.0.1")
    await before.dispose()

    after = create_async_engine(url)
    try:
        restarted = SqlAlchemyAttemptLimiter(async_sessionmaker(after), 2, WINDOW, clock)
        assert await restarted.retry_after("login:address:10.0.0.1") == 900
    finally:
        await after.dispose()


async def test_retry_after_counts_from_the_oldest_attempt_that_still_blocks(factory) -> None:
    clock = FixedClock(START)
    limiter = SqlAlchemyAttemptLimiter(factory, 2, WINDOW, clock)
    for minutes in (0, 5, 10):
        clock.current = START + timedelta(minutes=minutes)
        await limiter.record("key")

    clock.current = START + timedelta(minutes=12)

    assert await limiter.retry_after("key") == 8 * 60
    assert await limiter.retry_after("other") is None


async def test_recording_removes_the_expired_rows_of_that_key_only(factory) -> None:
    clock = FixedClock(START)
    limiter = SqlAlchemyAttemptLimiter(factory, 5, WINDOW, clock)
    await limiter.record("key")
    await limiter.record("other")

    clock.current = START + WINDOW
    await limiter.record("key")

    assert await count(factory, "key") == 1
    assert await count(factory, "other") == 1


async def test_registration_limit_uses_the_shared_storage(factory) -> None:
    limiter = SqlAlchemyAttemptLimiter(factory, 10, timedelta(minutes=60), FixedClock(START))
    handler = RegisterHandler(
        InMemoryUserRepository(),
        InMemoryRoleRepository(),
        FakePasswordHasher(),
        FakeUnitOfWork(),
        FakeAuditLogger(),
        limiter,
        enabled=True,
    )

    def command(index: int, address: str) -> RegisterCommand:
        return RegisterCommand(
            full_name="Jane Roe",
            email=f"jane{index}@empresa.com",
            phone_number=None,
            password=PASSWORD,
            client_address=address,
        )

    for index in range(10):
        await handler.handle(command(index, "10.0.0.1"))

    with pytest.raises(TooManyRegistrationsError) as raised:
        await handler.handle(command(10, "10.0.0.1"))
    await handler.handle(command(11, "10.0.0.2"))

    assert raised.value.retry_after_seconds == 3600
    assert await count(factory, "register:address:10.0.0.1") == 10
