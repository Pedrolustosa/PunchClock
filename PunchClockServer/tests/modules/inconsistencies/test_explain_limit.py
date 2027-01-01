import secrets
from collections.abc import AsyncIterator
from datetime import timedelta

import httpx
import pytest
from fastapi import FastAPI
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from punch_clock.core.config import Settings
from punch_clock.core.database import Base
from punch_clock.core.dependencies import get_explain_finding_handler
from punch_clock.core.errors import register_exception_handlers
from punch_clock.core.security import get_current_user
from punch_clock.modules.auth.application.dtos.authenticated_user import AuthenticatedUser
from punch_clock.modules.auth.infrastructure.in_memory_attempt_limiter import (
    InMemoryAttemptLimiter,
)
from punch_clock.modules.auth.infrastructure.models import AuthAttemptModel
from punch_clock.modules.auth.infrastructure.sql_attempt_limiter import SqlAlchemyAttemptLimiter
from punch_clock.modules.inconsistencies.api.router import router
from punch_clock.modules.inconsistencies.application.commands.explain_finding_command import (
    ExplainFindingCommand,
)
from punch_clock.modules.inconsistencies.application.handlers.explain_finding_handler import (
    ExplainFindingHandler,
    explain_key,
)
from punch_clock.modules.inconsistencies.domain.exceptions import (
    ExplainerDisabledError,
    ExplainLimitReachedError,
    FindingNotFoundError,
)
from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode
from punch_clock.modules.users.domain.user import User
from punch_clock.shared.audit import AuditAction
from punch_clock.shared.exceptions import ExternalServiceError
from punch_clock.shared.team_access import NotInTeamError
from tests.fakes import FakeFindingExplainer, actor_of
from tests.modules.inconsistencies.helpers import YESTERDAY, World, make_world, night

HOUR = timedelta(hours=1)
LIMIT = 3


class BrokenLimiter:
    async def retry_after(self, key: str) -> int | None:
        raise RuntimeError("database is locked")

    async def record(self, key: str) -> None:
        raise RuntimeError("database is locked")

    async def reset(self, key: str) -> None:
        raise RuntimeError("database is locked")


def scenario() -> World:
    world = make_world()
    world.reader.days = [night(world.ana.id, YESTERDAY), night(world.beto.id, YESTERDAY)]
    return world


def command(world: World, actor: User | None = None, user: User | None = None, code=None):
    return ExplainFindingCommand(
        actor=actor_of(actor or world.manager),
        user_id=(user or world.ana).id,
        work_date=YESTERDAY,
        code=code or InconsistencyCode.UNUSUAL_HOUR,
    )


def build(world: World, explainer, limiter=None, enabled: bool = True) -> ExplainFindingHandler:
    return ExplainFindingHandler(
        world.service,
        explainer,
        enabled,
        world.unit_of_work,
        world.audit,
        limiter or InMemoryAttemptLimiter(LIMIT, HOUR, world.clock),
    )


def explained(world: World) -> int:
    return sum(event.action == AuditAction.INCONSISTENCY_EXPLAINED for event in world.audit.events)


async def test_the_fourth_request_in_an_hour_is_refused_without_calling_the_provider() -> None:
    world = scenario()
    explainer = FakeFindingExplainer()
    handler = build(world, explainer)
    for _ in range(LIMIT):
        await handler.handle(command(world))

    with pytest.raises(ExplainLimitReachedError) as error:
        await handler.handle(command(world))

    assert len(explainer.payloads) == LIMIT
    assert explained(world) == LIMIT
    assert error.value.message == (
        "Limite de explicações por hora atingido. Tente novamente mais tarde."
    )
    assert 0 < error.value.retry_after_seconds <= 3600


async def test_the_quota_comes_back_after_an_hour() -> None:
    world = scenario()
    explainer = FakeFindingExplainer()
    handler = build(world, explainer)
    for _ in range(LIMIT):
        await handler.handle(command(world))

    world.clock.current += HOUR

    assert (await handler.handle(command(world))).text == "Explicação."
    assert len(explainer.payloads) == LIMIT + 1


async def test_a_failed_provider_call_still_uses_the_quota() -> None:
    world = scenario()
    failing = FakeFindingExplainer(fail=True)
    limiter = InMemoryAttemptLimiter(LIMIT, HOUR, world.clock)
    for _ in range(LIMIT):
        with pytest.raises(ExternalServiceError):
            await build(world, failing, limiter).handle(command(world))
    working = FakeFindingExplainer()

    with pytest.raises(ExplainLimitReachedError):
        await build(world, working, limiter).handle(command(world))

    assert len(failing.payloads) == LIMIT
    assert working.payloads == []


async def test_cheap_refusals_do_not_use_the_quota() -> None:
    world = scenario()
    limiter = InMemoryAttemptLimiter(1, HOUR, world.clock)
    explainer = FakeFindingExplainer()

    with pytest.raises(NotInTeamError):
        await build(world, explainer, limiter).handle(command(world, user=world.beto))
    with pytest.raises(FindingNotFoundError):
        await build(world, explainer, limiter).handle(
            command(world, code=InconsistencyCode.LONG_DAY)
        )
    with pytest.raises(ExplainerDisabledError):
        await build(world, explainer, limiter, enabled=False).handle(command(world))

    assert await limiter.retry_after(explain_key(world.manager.id)) is None
    assert (await build(world, explainer, limiter).handle(command(world))).text == "Explicação."


async def test_the_limit_is_per_reviewer() -> None:
    world = scenario()
    explainer = FakeFindingExplainer()
    handler = build(world, explainer)
    for _ in range(LIMIT):
        await handler.handle(command(world))
    with pytest.raises(ExplainLimitReachedError):
        await handler.handle(command(world))

    for _ in range(LIMIT):
        await handler.handle(command(world, actor=world.admin, user=world.beto))

    assert len(explainer.payloads) == 2 * LIMIT


async def test_a_broken_limiter_fails_closed() -> None:
    world = scenario()
    explainer = FakeFindingExplainer()

    with pytest.raises(ExternalServiceError):
        await build(world, explainer, BrokenLimiter()).handle(command(world))

    assert explainer.payloads == []
    assert world.audit.events == []


def test_the_key_fits_the_attempts_table() -> None:
    world = make_world()

    assert explain_key(world.manager.id) == f"explain:user:{world.manager.id}"
    assert len(explain_key(world.manager.id)) <= AuthAttemptModel.__table__.c.key.type.length


def settings(**values: object) -> Settings:
    return Settings(_env_file=None, jwt_secret_key=secrets.token_urlsafe(48), **values)


def test_the_default_limit_is_30_per_hour(monkeypatch) -> None:
    monkeypatch.delenv("AI_EXPLAIN_LIMIT_PER_HOUR", raising=False)

    assert settings().ai_explain_limit_per_hour == 30


@pytest.mark.parametrize("value", [1, 1000])
def test_the_limit_accepts_the_edges(value: int) -> None:
    assert settings(ai_explain_limit_per_hour=value).ai_explain_limit_per_hour == value


@pytest.mark.parametrize("value", [0, 1001, -5])
def test_a_limit_outside_the_range_is_refused(value: int) -> None:
    with pytest.raises(ValidationError, match="ai_explain_limit_per_hour"):
        settings(ai_explain_limit_per_hour=value)


@pytest.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    created = create_async_engine(
        "sqlite+aiosqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    async with created.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    yield created
    await created.dispose()


async def test_the_api_answers_429_with_retry_after(engine: AsyncEngine) -> None:
    world = scenario()
    explainer = FakeFindingExplainer()
    limiter = SqlAlchemyAttemptLimiter(
        async_sessionmaker(engine, expire_on_commit=False), LIMIT, HOUR, world.clock
    )
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_explain_finding_handler] = lambda: build(world, explainer, limiter)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        user_id=world.manager.id,
        email=world.manager.email,
        full_name=world.manager.full_name,
        roles=tuple(role.value for role in world.manager.roles),
    )
    body = {"userId": str(world.ana.id), "workDate": YESTERDAY.isoformat(), "code": "UnusualHour"}
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="https://test") as client:
        answers = [await client.post("/api/inconsistencies/explain", json=body) for _ in range(4)]
        world.clock.current += HOUR
        after_an_hour = await client.post("/api/inconsistencies/explain", json=body)

    assert [answer.status_code for answer in answers] == [200, 200, 200, 429]
    refused = answers[-1]
    assert 0 < int(refused.headers["Retry-After"]) <= 3600
    assert refused.json()["detail"] == (
        "Limite de explicações por hora atingido. Tente novamente mais tarde."
    )
    assert after_an_hour.status_code == 200
    assert len(explainer.payloads) == LIMIT + 1
    assert explained(world) == LIMIT + 1
