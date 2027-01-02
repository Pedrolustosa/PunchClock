import os
import secrets
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

SERVER_ROOT = Path(__file__).resolve().parents[2]


def alembic(database: Path, *arguments: str) -> None:
    environment = {
        **os.environ,
        "DATABASE_URL": f"sqlite+aiosqlite:///{database.as_posix()}",
        "JWT_SECRET_KEY": secrets.token_urlsafe(48),
    }
    subprocess.run(
        [sys.executable, "-m", "alembic", *arguments],
        cwd=SERVER_ROOT,
        env=environment,
        check=True,
        capture_output=True,
    )


def test_existing_users_become_approved(tmp_path: Path) -> None:
    database = tmp_path / "migration.db"
    alembic(database, "upgrade", "0017")
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute(
            "INSERT INTO users (id, full_name, email, password_hash, created_at, is_active) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            ("a" * 32, "Ana", "ana@empresa.com", "hash", "2026-01-01 00:00:00", 0),
        )

    alembic(database, "upgrade", "0018")

    with closing(sqlite3.connect(database)) as connection, connection:
        status = connection.execute("SELECT registration_status FROM users").fetchall()
        indexes = {row[1] for row in connection.execute("PRAGMA index_list(users)")}
    assert status == [("Approved",)]
    assert "ix_users_registration_status" in indexes

    alembic(database, "downgrade", "0017")

    with closing(sqlite3.connect(database)) as connection, connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(users)")}
    assert "registration_status" not in columns
