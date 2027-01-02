import secrets
import sqlite3
from collections.abc import AsyncIterator
from contextlib import closing
from pathlib import Path

import pytest

from punch_clock.core import config, database
from punch_clock.core.demo_seed import DemoSeedError, seed_demo


def clear_caches() -> None:
    config.get_settings.cache_clear()
    database.get_session_factory.cache_clear()
    database.get_engine.cache_clear()


@pytest.fixture
async def demo_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[Path]:
    path = tmp_path / "demo.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{path.as_posix()}")
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", f"Aa1{secrets.token_urlsafe(12)}")
    monkeypatch.setenv("SEED_DEMO_PASSWORD", f"Bb2{secrets.token_urlsafe(12)}")
    clear_caches()
    yield path
    await database.get_engine().dispose()
    clear_caches()


def rows(path: Path, sql: str) -> list[tuple]:
    with closing(sqlite3.connect(path)) as connection, connection:
        return connection.execute(sql).fetchall()


def counts(path: Path, sql: str) -> dict[str, int]:
    return dict(rows(path, sql))


async def test_demo_seed_covers_every_flow_and_runs_once(demo_database: Path) -> None:
    summary = await seed_demo(config.get_settings())
    second = await seed_demo(config.get_settings())

    assert summary is not None and summary["employees"] == 9
    assert second is None
    assert counts(demo_database, "select role_name, count(*) from user_roles group by 1") == {
        "Admin": 1,
        "Employee": 9,
        "HR": 1,
        "Manager": 2,
        "SeniorManager": 1,
    }
    assert rows(demo_database, "select full_name from users where is_active = 0") == [
        ("Dora Mendes",)
    ]
    assert rows(demo_database, "select count(*) from users where manager_id is null")[0][0] == 4
    assert rows(
        demo_database,
        "select u.full_name from users u join users m on u.manager_id = m.id"
        " where m.full_name = 'Paula Ribeiro' order by 1",
    ) == [("Marina Alves",), ("Rafael Costa",)]
    assert counts(demo_database, "select status, count(*) from adjustment_requests group by 1") == {
        "Approved": 3,
        "Cancelled": 1,
        "Pending": 2,
        "Rejected": 1,
    }
    assert counts(demo_database, "select kind, count(*) from absences group by 1") == {
        "Compensation": 1,
        "JustifiedAbsence": 2,
        "MedicalCertificate": 1,
        "Vacation": 2,
    }
    assert rows(demo_database, "select count(*) from month_closures")[0][0] == 1
    assert rows(demo_database, "select count(*) from hour_bank_entries")[0][0] == 3
    assert sorted(rows(demo_database, "select status from punch_locations")) == [
        ("Inside",),
        ("Outside",),
    ]
    assert rows(demo_database, "select count(*) from inconsistency_dismissals")[0][0] == 1
    assert rows(demo_database, "select count(*) from holidays")[0][0] > 0
    assert rows(demo_database, "select count(*) from punches where origin = 'Adjustment'")[0][0] > 0
    assert rows(demo_database, "select count(*) from notifications")[0][0] > 0
    assert rows(demo_database, "select count(*) from audit_logs")[0][0] > 0


async def test_demo_seed_requires_its_password(
    demo_database: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SEED_DEMO_PASSWORD")
    clear_caches()

    with pytest.raises(DemoSeedError, match="SEED_DEMO_PASSWORD"):
        await seed_demo(config.get_settings())

    assert not demo_database.exists()
