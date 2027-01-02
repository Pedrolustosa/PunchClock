import json
import os
import secrets
import shutil
import sqlite3
import subprocess
import sys
from collections.abc import AsyncIterator
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from punch_clock.core.config import Settings
from punch_clock.maintenance.data_purger import DataPurger
from punch_clock.maintenance.purge_summary import PurgeSummary
from punch_clock.modules.audit.infrastructure.models import AuditLogModel
from punch_clock.modules.auth.infrastructure.models import RefreshTokenModel
from punch_clock.modules.notifications.infrastructure.models import NotificationModel
from tests.core.test_registration_migration import SERVER_ROOT, alembic
from tests.fakes import FixedClock

NOW = datetime(2026, 12, 31, 12, 0, tzinfo=UTC)
USER = UUID("a" * 32)
SECOND = timedelta(seconds=1)


@pytest.fixture(scope="module")
def template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    database = tmp_path_factory.mktemp("purge") / "template.db"
    alembic(database, "upgrade", "head")
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute(
            "INSERT INTO users (id, full_name, email, password_hash, created_at, is_active) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (USER.hex, "Ana", "ana@empresa.com", "hash", "2026-01-01 00:00:00", 1),
        )
    return database


@pytest.fixture
def database(template: Path, tmp_path: Path) -> Path:
    path = tmp_path / "purge.db"
    shutil.copy(template, path)
    return path


@pytest.fixture
async def sessions(database: Path) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_async_engine(f"sqlite+aiosqlite:///{database.as_posix()}")
    event.listen(
        engine.sync_engine,
        "connect",
        lambda connection, _: connection.execute("PRAGMA foreign_keys=ON"),
    )
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


def settings(audit_days: int = 0) -> Settings:
    return Settings(
        retention_notifications_days=180,
        retention_refresh_tokens_days=30,
        retention_audit_days=audit_days,
    )


def notification(created_at: datetime, read: bool = False) -> NotificationModel:
    return NotificationModel(
        id=uuid4(),
        user_id=USER,
        kind="AdjustmentApproved",
        params="{}",
        link="/adjustments",
        created_at=created_at,
        read_at=created_at if read else None,
        dedupe_key=None,
    )


def token(expires_at: datetime, revoked_at: datetime | None = None) -> RefreshTokenModel:
    return RefreshTokenModel(
        id=uuid4(),
        user_id=USER,
        token_hash=secrets.token_hex(32),
        expires_at=expires_at,
        created_at=NOW - timedelta(days=400),
        revoked_at=revoked_at,
    )


def audit_log(occurred_at: datetime) -> AuditLogModel:
    return AuditLogModel(
        id=uuid4(),
        occurred_at=occurred_at,
        actor_id=None,
        actor_name="System",
        actor_email=None,
        action="Holiday.Created",
        entity_type="Holiday",
        entity_id=None,
        subject_user_id=None,
        subject_name=None,
        details="{}",
    )


async def add(sessions: async_sessionmaker[AsyncSession], *models: object) -> list[UUID]:
    async with sessions() as session:
        session.add_all(models)
        await session.commit()
    return [model.id for model in models]


async def ids(sessions: async_sessionmaker[AsyncSession], model: type) -> set[UUID]:
    async with sessions() as session:
        return set(await session.scalars(select(model.id)))


async def purged_events(sessions: async_sessionmaker[AsyncSession]) -> list[AuditLogModel]:
    async with sessions() as session:
        return list(
            await session.scalars(
                select(AuditLogModel).where(AuditLogModel.action == "Maintenance.Purged")
            )
        )


def purger(sessions: async_sessionmaker[AsyncSession], audit_days: int = 0) -> DataPurger:
    return DataPurger(sessions, settings(audit_days), FixedClock(NOW))


async def test_notifications_older_than_the_cutoff_go_read_or_not(sessions) -> None:
    cutoff = NOW - timedelta(days=180)
    old_read, old_unread, at_cutoff, recent = await add(
        sessions,
        notification(cutoff - SECOND, read=True),
        notification(cutoff - SECOND),
        notification(cutoff),
        notification(cutoff + SECOND),
    )

    summary = await purger(sessions).run(dry_run=False)

    assert summary.notifications == 2
    assert await ids(sessions, NotificationModel) == {at_cutoff, recent}
    assert {old_read, old_unread}.isdisjoint(await ids(sessions, NotificationModel))


async def test_only_tokens_expired_or_revoked_before_the_cutoff_go(sessions) -> None:
    cutoff = NOW - timedelta(days=30)
    future = NOW + timedelta(days=7)
    _, _, recently_expired, recently_revoked, valid = await add(
        sessions,
        token(cutoff - SECOND),
        token(future, revoked_at=cutoff - SECOND),
        token(cutoff + timedelta(days=1)),
        token(future, revoked_at=cutoff + SECOND),
        token(future),
    )

    summary = await purger(sessions).run(dry_run=False)

    assert summary.refresh_tokens == 2
    assert await ids(sessions, RefreshTokenModel) == {recently_expired, recently_revoked, valid}


async def test_audit_is_kept_forever_when_retention_is_zero(sessions) -> None:
    ancient = await add(sessions, audit_log(NOW - timedelta(days=4000)))

    summary = await purger(sessions, audit_days=0).run(dry_run=False)

    assert summary.audit_logs == 0
    assert set(ancient) <= await ids(sessions, AuditLogModel)


async def test_audit_older_than_the_retention_goes(sessions) -> None:
    old, kept = await add(
        sessions, audit_log(NOW - timedelta(days=401)), audit_log(NOW - timedelta(days=399))
    )

    summary = await purger(sessions, audit_days=400).run(dry_run=False)

    assert summary.audit_logs == 1
    remaining = await ids(sessions, AuditLogModel)
    assert kept in remaining and old not in remaining


@pytest.mark.parametrize("days", [1, 90, 364])
def test_audit_retention_under_a_year_is_refused(days: int) -> None:
    with pytest.raises(ValidationError, match="RETENTION_AUDIT_DAYS"):
        settings(audit_days=days)


@pytest.mark.parametrize("days", [0, 365, 2000])
def test_audit_retention_of_zero_or_a_year_is_accepted(days: int) -> None:
    assert settings(audit_days=days).retention_audit_days == days


def test_retention_defaults() -> None:
    fields = Settings.model_fields
    assert fields["retention_notifications_days"].default == 180
    assert fields["retention_refresh_tokens_days"].default == 30
    assert fields["retention_audit_days"].default == 0


async def seed_old_data(sessions) -> None:
    await add(
        sessions,
        notification(NOW - timedelta(days=200)),
        notification(NOW - timedelta(days=190), read=True),
        token(NOW - timedelta(days=60)),
        audit_log(NOW - timedelta(days=500)),
        audit_log(NOW - timedelta(days=10)),
    )


async def test_dry_run_counts_without_deleting_or_auditing(sessions) -> None:
    await seed_old_data(sessions)
    before = [
        await ids(sessions, model)
        for model in (NotificationModel, RefreshTokenModel, AuditLogModel)
    ]

    summary = await purger(sessions, audit_days=400).run(dry_run=True)

    assert summary == PurgeSummary(notifications=2, refresh_tokens=1, audit_logs=1)
    after = [
        await ids(sessions, model)
        for model in (NotificationModel, RefreshTokenModel, AuditLogModel)
    ]
    assert after == before
    assert await purged_events(sessions) == []


async def test_real_run_records_one_system_event_and_is_idempotent(sessions) -> None:
    await seed_old_data(sessions)

    first = await purger(sessions, audit_days=400).run(dry_run=False)
    second = await purger(sessions, audit_days=400).run(dry_run=False)

    assert first == PurgeSummary(notifications=2, refresh_tokens=1, audit_logs=1)
    assert second == PurgeSummary(notifications=0, refresh_tokens=0, audit_logs=0)
    events = await purged_events(sessions)
    assert len(events) == 2
    assert [json.loads(event.details) for event in events] == [
        {"notifications": 2, "refreshTokens": 1, "auditLogs": 1},
        {"notifications": 0, "refreshTokens": 0, "auditLogs": 0},
    ]
    assert all(event.actor_id is None and event.actor_name == "System" for event in events)
    assert {event.entity_type for event in events} == {"Maintenance"}
    assert all(event.occurred_at == NOW for event in events)


def run_command(database: Path, *arguments: str, **environment: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "punch_clock.maintenance", *arguments],
        cwd=SERVER_ROOT,
        env={
            **os.environ,
            "DATABASE_URL": f"sqlite+aiosqlite:///{database.as_posix()}",
            "JWT_SECRET_KEY": secrets.token_urlsafe(48),
            "RETENTION_AUDIT_DAYS": "0",
            **environment,
        },
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


async def test_command_prints_the_counts_and_exits_zero(database: Path, sessions) -> None:
    await seed_old_data(sessions)

    dry = run_command(database, "purge", "--dry-run")
    real = run_command(database, "purge")
    again = run_command(database, "purge")

    assert dry.returncode == 0, dry.stderr
    assert dry.stdout.splitlines()[0].startswith("notificações: 2, tokens: 1, auditoria: 0")
    assert real.returncode == 0, real.stderr
    assert real.stdout.strip() == "notificações: 2, tokens: 1, auditoria: 0"
    assert again.stdout.strip() == "notificações: 0, tokens: 0, auditoria: 0"
    assert len(await purged_events(sessions)) == 2


def test_command_fails_on_invalid_retention(database: Path) -> None:
    result = run_command(database, "purge", RETENTION_AUDIT_DAYS="30")

    assert result.returncode != 0
    assert "RETENTION_AUDIT_DAYS" in result.stderr


def test_command_fails_without_the_schema(tmp_path: Path) -> None:
    result = run_command(tmp_path / "empty.db", "purge")

    assert result.returncode != 0
    assert "Purge failed" in result.stderr


def test_command_requires_a_subcommand(database: Path) -> None:
    assert run_command(database).returncode != 0


def test_command_does_not_load_the_http_layer() -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys, punch_clock.maintenance.__main__; "
            "print(sorted(m for m in sys.modules if m in ('fastapi', 'punch_clock.main')))",
        ],
        cwd=SERVER_ROOT,
        env={**os.environ, "JWT_SECRET_KEY": secrets.token_urlsafe(48)},
        capture_output=True,
        text=True,
        check=True,
    )

    assert result.stdout.strip() == "[]"
