import asyncio
import json
import os
import secrets
import subprocess
import sys
from dataclasses import replace
from datetime import UTC, date, datetime, time
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from punch_clock.modules.adjustments.infrastructure.models import AdjustmentRequestModel
from punch_clock.modules.audit.infrastructure.models import AuditLogModel
from punch_clock.modules.punches.infrastructure.models import PunchModel
from punch_clock.modules.users.domain.anonymization import anonymized_name
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.infrastructure.user_repository import SqlAlchemyUserRepository
from tests.modules.users.personal_data_seed import (
    ADMIN,
    DONE,
    HR,
    MANAGER,
    OTHER,
    former_employee,
    seed_work,
)
from tests.sql_database import sql_sessions

SERVER_ROOT = Path(__file__).resolve().parents[2]
ANA = former_employee()
BEA = former_employee(
    full_name="Bea Aberta", email="bea@example.com", phone_number=None, registration_number="B1"
)
DORA = former_employee(
    full_name="Dora Pendente", email="dora@example.com", phone_number=None, registration_number="D1"
)
CARL = replace(OTHER, id=uuid4(), email="carl@example.com", full_name="Carl Ativo")


async def prepare(path: Path) -> None:
    people = (ADMIN, HR, MANAGER, OTHER, ANA, BEA, DORA, CARL)
    async with sql_sessions(*people, path=path) as made, made() as session:
        await seed_work(session, ANA)
        session.add(
            PunchModel(
                id=uuid4(),
                user_id=BEA.id,
                type="Entry",
                punched_at=datetime(2020, 2, 3, 11, tzinfo=UTC),
                work_date=date(2020, 2, 3),
                origin="Clock",
            )
        )
        session.add(
            AdjustmentRequestModel(
                id=uuid4(),
                user_id=DORA.id,
                work_date=date(2020, 1, 10),
                kind="Add",
                punch_type="Exit",
                requested_at=datetime.combine(date(2020, 1, 10), time(20), UTC),
                reason="Pendente",
                status="Pending",
                created_at=DONE,
                updated_at=DONE,
            )
        )
        await session.commit()


@pytest.fixture
def database(tmp_path: Path) -> Path:
    path = tmp_path / "app.db"
    asyncio.run(prepare(path))
    return path


def run(database: Path, *arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "punch_clock.maintenance", "anonymize", *arguments],
        cwd=SERVER_ROOT,
        env={
            **os.environ,
            "DATABASE_URL": f"sqlite+aiosqlite:///{database.as_posix()}",
            "JWT_SECRET_KEY": secrets.token_urlsafe(48),
        },
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def read(database: Path, action) -> object:
    async def query():
        engine = create_async_engine(f"sqlite+aiosqlite:///{database.as_posix()}")
        try:
            async with async_sessionmaker(engine)() as session:
                return await action(session)
        finally:
            await engine.dispose()

    return asyncio.run(query())


async def load(session: AsyncSession, user: User) -> User:
    stored = await SqlAlchemyUserRepository(session).get_by_id(user.id)
    assert stored is not None
    return stored


def stored(database: Path, user: User) -> User:
    return read(database, lambda session: load(session, user))


async def anonymization_events(session: AsyncSession) -> list[AuditLogModel]:
    return list(
        await session.scalars(
            select(AuditLogModel).where(AuditLogModel.action == "Employee.Anonymized")
        )
    )


def test_one_user_dry_run_changes_nothing(database: Path) -> None:
    result = run(database, "--user", str(ANA.id), "--reason", "RetentionElapsed", "--dry-run")

    assert result.returncode == 0, result.stderr
    assert f"anonimizado: {ANA.id}" in result.stdout
    assert "users: 1" in result.stdout
    assert "simulação: nada foi gravado" in result.stdout
    assert stored(database, ANA).full_name == ANA.full_name
    assert read(database, anonymization_events) == []


def test_one_user_is_anonymized_by_the_system(database: Path) -> None:
    result = run(database, "--user", str(ANA.id), "--reason", "RetentionElapsed")

    assert result.returncode == 0, result.stderr
    assert "audit_logs:" in result.stdout
    assert stored(database, ANA).full_name == anonymized_name(ANA.id)
    [event] = read(database, anonymization_events)
    assert event.actor_id is None
    assert event.actor_name == "System"
    assert json.loads(event.details)["source"] == "Cli"


def test_repeating_one_user_is_skipped(database: Path) -> None:
    run(database, "--user", str(ANA.id), "--reason", "RetentionElapsed")

    result = run(database, "--user", str(ANA.id), "--reason", "RetentionElapsed")

    assert result.returncode == 0, result.stderr
    assert f"ignorado: {ANA.id} já anonimizado" in result.stdout


def test_refused_user_exits_with_one_and_the_code(database: Path) -> None:
    result = run(database, "--user", str(BEA.id), "--reason", "RetentionElapsed")

    assert result.returncode == 1
    assert "user.anonymization_open_months" in result.stderr
    assert "Bea" not in result.stderr
    assert stored(database, BEA).full_name == BEA.full_name


def test_unknown_user_exits_with_one(database: Path) -> None:
    result = run(database, "--user", str(uuid4()), "--reason", "Other")

    assert result.returncode == 1
    assert "user.not_found" in result.stderr


def test_batch_dry_run_then_real_run(database: Path) -> None:
    expected = (
        "anonimizados: 1, ignorados: 2, motivos: user.anonymization_open_months=1, "
        "user.anonymization_pending_adjustments=1"
    )

    dry = run(database, "--inactive-for-days", "365", "--reason", "RetentionElapsed", "--dry-run")
    assert dry.returncode == 0, dry.stderr
    assert expected in dry.stdout
    assert stored(database, ANA).anonymized_at is None

    real = run(database, "--inactive-for-days", "365", "--reason", "RetentionElapsed")
    assert real.returncode == 0, real.stderr
    assert expected in real.stdout
    assert stored(database, ANA).anonymized_at is not None
    assert stored(database, BEA).anonymized_at is None
    assert stored(database, DORA).anonymized_at is None
    assert stored(database, CARL).anonymized_at is None
    assert len(read(database, anonymization_events)) == 1

    again = run(database, "--inactive-for-days", "365", "--reason", "RetentionElapsed")
    assert "anonimizados: 0, ignorados: 2" in again.stdout


def test_batch_respects_a_longer_inactivity(database: Path) -> None:
    result = run(database, "--inactive-for-days", "36500", "--reason", "RetentionElapsed")

    assert result.returncode == 0, result.stderr
    assert "anonimizados: 0, ignorados: 3" in result.stdout
    assert "user.anonymization_retention=1" in result.stdout


@pytest.mark.parametrize(
    "arguments",
    [
        ["--inactive-for-days", "10", "--reason", "DataSubjectRequest", "--override-retention"],
        ["--user", str(uuid4()), "--reason", "Other", "--override-retention"],
        ["--user", str(uuid4()), "--reason", "Whatever"],
        ["--reason", "Other"],
    ],
    ids=["batch-override", "override-without-request", "unknown-reason", "no-target"],
)
def test_invalid_combinations_exit_with_two(database: Path, arguments: list[str]) -> None:
    result = run(database, *arguments)

    assert result.returncode == 2
    assert result.stdout == ""
