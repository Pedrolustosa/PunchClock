import sqlite3
from contextlib import closing
from pathlib import Path

from tests.core.test_registration_migration import alembic

ANA = "a" * 32
BRUNO = "b" * 32
COLUMNS = "user_id, start_time, end_time, lunch_minutes, tolerance_minutes, work_days, updated_at"


def insert_user(connection: sqlite3.Connection, user_id: str, email: str) -> None:
    connection.execute(
        "INSERT INTO users (id, full_name, email, password_hash, created_at, is_active) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (user_id, email, email, "hash", "2026-01-01 00:00:00", 1),
    )


def rows(database: Path, columns: str = COLUMNS) -> list[tuple]:
    with closing(sqlite3.connect(database)) as connection, connection:
        return connection.execute(
            f"SELECT {columns} FROM work_schedules ORDER BY user_id, start_time"
        ).fetchall()


def primary_key(database: Path) -> list[str]:
    with closing(sqlite3.connect(database)) as connection, connection:
        info = connection.execute("PRAGMA table_info(work_schedules)").fetchall()
    return [row[1] for row in sorted(info, key=lambda row: row[5]) if row[5]]


def test_existing_schedules_become_base_versions(tmp_path: Path) -> None:
    database = tmp_path / "migration.db"
    alembic(database, "upgrade", "0018")
    with closing(sqlite3.connect(database)) as connection, connection:
        insert_user(connection, ANA, "ana@empresa.com")
        insert_user(connection, BRUNO, "bruno@empresa.com")
        connection.executemany(
            f"INSERT INTO work_schedules ({COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (ANA, "08:00:00", "17:00:00", 60, 10, "Monday,Friday", "2026-05-01 10:00:00"),
                (BRUNO, "07:30:00", "13:30:00", 0, 5, "Saturday", "2026-06-01 10:00:00"),
            ],
        )
    original = rows(database)

    alembic(database, "upgrade", "head")

    assert rows(database) == original
    assert rows(database, "effective_from") == [("2000-01-01",), ("2000-01-01",)]
    assert primary_key(database) == ["user_id", "effective_from"]
    with closing(sqlite3.connect(database)) as connection, connection:
        indexes = {row[1] for row in connection.execute("PRAGMA index_list(work_schedules)")}
        defaults = [row[4] for row in connection.execute("PRAGMA table_info(work_schedules)")]
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master")}
        connection.execute(
            f"INSERT INTO work_schedules ({COLUMNS}, effective_from) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (ANA, "09:00:00", "15:00:00", 60, 10, "Monday", "2026-12-01 10:00:00", "2020-06-01"),
        )
    assert "ix_work_schedules_user_id_effective_from" in indexes
    assert defaults == [None] * len(defaults)
    assert "month_snapshot_schedules" in tables

    alembic(database, "downgrade", "0018")

    assert primary_key(database) == ["user_id"]
    assert rows(database) == [
        (ANA, "09:00:00", "15:00:00", 60, 10, "Monday", "2026-12-01 10:00:00"),
        original[1],
    ]
    with closing(sqlite3.connect(database)) as connection, connection:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master")}
    assert "month_snapshot_schedules" not in tables

    alembic(database, "upgrade", "head")

    assert rows(database, "effective_from") == [("2000-01-01",), ("2000-01-01",)]
