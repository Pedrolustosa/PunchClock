import os
import secrets
import sqlite3
import subprocess
import sys
from contextlib import closing
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from punch_clock.maintenance.backup_error import BackupError
from punch_clock.maintenance.database_backup import DatabaseBackup
from punch_clock.maintenance.sqlite_location import sqlite_file
from tests.core.test_registration_migration import SERVER_ROOT
from tests.fakes import FixedClock

NOW = datetime(2026, 12, 31, 23, 45, 7, tzinfo=UTC)
USERS = [("u1", "Ana Lima", "ana@empresa.com"), ("u2", "Bruno Dias", "bruno@empresa.com")]


def make_database(path: Path, journal_mode: str = "delete") -> Path:
    with closing(sqlite3.connect(path)) as connection:
        connection.execute(f"PRAGMA journal_mode={journal_mode}")
        connection.execute("CREATE TABLE users (id TEXT PRIMARY KEY, full_name TEXT, email TEXT)")
        connection.executemany("INSERT INTO users VALUES (?, ?, ?)", USERS)
        connection.commit()
    return path


def users_of(path: Path) -> list[tuple[str, str, str]]:
    with closing(sqlite3.connect(path)) as connection:
        return connection.execute("SELECT id, full_name, email FROM users ORDER BY id").fetchall()


def backup(clock_now: datetime = NOW) -> DatabaseBackup:
    return DatabaseBackup(FixedClock(clock_now))


def test_copy_is_named_by_the_utc_time_and_holds_the_same_users(tmp_path: Path) -> None:
    source = make_database(tmp_path / "app.db")
    recife = NOW.astimezone(timezone(timedelta(hours=-3)))

    result = backup(recife).create(source, tmp_path / "backups", keep=14)

    assert result.path == tmp_path / "backups" / "app-20261231-234507.db"
    assert result.integrity == "ok"
    assert result.size_bytes == result.path.stat().st_size > 0
    assert users_of(result.path) == USERS
    with closing(sqlite3.connect(result.path)) as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)


@pytest.mark.parametrize("journal_mode", ["delete", "wal"])
def test_copy_is_consistent_while_another_connection_is_writing(
    tmp_path: Path, journal_mode: str
) -> None:
    source = make_database(tmp_path / "app.db", journal_mode)
    with closing(sqlite3.connect(source, isolation_level=None)) as writer:
        writer.execute("BEGIN IMMEDIATE")
        writer.execute("INSERT INTO users VALUES ('u3', 'Caio Reis', 'caio@empresa.com')")

        result = backup().create(source, tmp_path / "backups", keep=14)

        writer.execute("COMMIT")

    assert result.integrity == "ok"
    assert users_of(result.path) == USERS
    assert len(users_of(source)) == 3


def test_keep_leaves_only_the_newest_copies_and_other_files(tmp_path: Path) -> None:
    source = make_database(tmp_path / "app.db")
    folder = tmp_path / "backups"
    folder.mkdir()
    old = [folder / f"app-2026122{day}-030000.db" for day in range(5)]
    others = [
        folder / "app-latest.db",
        folder / "notes.txt",
        folder / "app-20261220-030000.db.bak",
        folder / "app-2026122-030000.db",
    ]
    for item in [*old, *others]:
        item.write_bytes(b"x")

    result = backup().create(source, folder, keep=3)

    remaining = sorted(item.name for item in folder.iterdir())
    assert remaining == sorted(
        [result.path.name, old[4].name, old[3].name, *(item.name for item in others)]
    )
    assert set(result.removed) == {old[0], old[1], old[2]}


def test_keep_below_one_is_refused(tmp_path: Path) -> None:
    source = make_database(tmp_path / "app.db")

    with pytest.raises(BackupError, match="at least 1"):
        backup().create(source, tmp_path / "backups", keep=0)


def test_corrupted_database_leaves_no_copy(tmp_path: Path) -> None:
    source = tmp_path / "app.db"
    source.write_bytes(b"not a database" * 512)
    folder = tmp_path / "backups"

    with pytest.raises(BackupError, match="Backup failed"):
        backup().create(source, folder, keep=14)

    assert list(folder.iterdir()) == []


def test_copy_without_the_users_table_is_deleted(tmp_path: Path) -> None:
    source = tmp_path / "app.db"
    with closing(sqlite3.connect(source)) as connection:
        connection.execute("CREATE TABLE other (id INTEGER)")
    folder = tmp_path / "backups"

    with pytest.raises(BackupError, match="'users'"):
        backup().create(source, folder, keep=14)

    assert list(folder.iterdir()) == []


def test_copy_failing_the_integrity_check_is_deleted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = make_database(tmp_path / "app.db")
    folder = tmp_path / "backups"

    def corrupt(self: DatabaseBackup, origin: Path, target: Path) -> None:
        target.write_bytes(origin.read_bytes()[:100] + b"\x00" * 4000)

    monkeypatch.setattr(DatabaseBackup, "_copy", corrupt)

    with pytest.raises(BackupError):
        backup().create(source, folder, keep=14)

    assert list(folder.iterdir()) == []


def test_a_second_copy_in_the_same_second_never_overwrites(tmp_path: Path) -> None:
    source = make_database(tmp_path / "app.db")
    folder = tmp_path / "backups"
    first = backup().create(source, folder, keep=14)
    content = first.path.read_bytes()

    with pytest.raises(BackupError, match="already exists"):
        backup().create(source, folder, keep=14)

    assert first.path.read_bytes() == content
    assert [item.name for item in folder.iterdir()] == [first.path.name]


@pytest.mark.parametrize(
    ("url", "message"),
    [
        ("postgresql+asyncpg://user@localhost/punch", "only a SQLite file database"),
        ("sqlite+aiosqlite://", "in-memory"),
        ("sqlite+aiosqlite:///:memory:", "in-memory"),
        ("sqlite+aiosqlite:///file:app?mode=memory&uri=true", "in-memory"),
        ("not a url", "not a valid database URL"),
    ],
)
def test_database_url_must_be_a_sqlite_file(url: str, message: str) -> None:
    with pytest.raises(BackupError, match=message):
        sqlite_file(url)


def test_missing_database_file_is_reported(tmp_path: Path) -> None:
    with pytest.raises(BackupError, match="not found"):
        sqlite_file(f"sqlite+aiosqlite:///{(tmp_path / 'missing.db').as_posix()}")


def test_sqlite_url_resolves_to_the_file(tmp_path: Path) -> None:
    source = make_database(tmp_path / "app.db")

    assert sqlite_file(f"sqlite+aiosqlite:///{source.as_posix()}") == source.resolve()


def run_backup(database: Path, *arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "punch_clock.maintenance", "backup", *arguments],
        cwd=SERVER_ROOT,
        env={
            **os.environ,
            "DATABASE_URL": f"sqlite+aiosqlite:///{database.as_posix()}",
            "JWT_SECRET_KEY": secrets.token_urlsafe(48),
            "RETENTION_AUDIT_DAYS": "0",
        },
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def test_command_prints_the_copy_and_exits_zero(tmp_path: Path) -> None:
    source = make_database(tmp_path / "app.db")
    folder = tmp_path / "backups"

    result = run_backup(source, "--to", str(folder), "--keep", "2")

    assert result.returncode == 0, result.stderr
    [copy] = list(folder.iterdir())
    assert f"backup: {copy}" in result.stdout
    assert f"tamanho: {copy.stat().st_size} bytes" in result.stdout
    assert "verificação: ok" in result.stdout


def test_command_fails_on_a_corrupted_database(tmp_path: Path) -> None:
    source = tmp_path / "app.db"
    source.write_bytes(b"garbage" * 1000)
    folder = tmp_path / "backups"

    result = run_backup(source, "--to", str(folder))

    assert result.returncode == 1
    assert "Backup failed" in result.stderr
    assert list(folder.iterdir()) == []


def test_command_refuses_keep_zero(tmp_path: Path) -> None:
    source = make_database(tmp_path / "app.db")

    result = run_backup(source, "--to", str(tmp_path / "backups"), "--keep", "0")

    assert result.returncode == 2
    assert "must be at least 1" in result.stderr
