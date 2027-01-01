from pathlib import Path

from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

from punch_clock.maintenance.backup_error import BackupError

MEMORY_DATABASES = {"", ":memory:"}


def sqlite_file(database_url: str) -> Path:
    try:
        url = make_url(database_url)
    except ArgumentError as error:
        raise BackupError("DATABASE_URL is not a valid database URL.") from error
    if url.get_backend_name() != "sqlite":
        raise BackupError(
            f"Backup supports only a SQLite file database, but DATABASE_URL uses "
            f"'{url.get_backend_name()}'."
        )
    database = url.database or ""
    if database in MEMORY_DATABASES or url.query.get("mode") == "memory":
        raise BackupError("DATABASE_URL points to an in-memory SQLite database, not a file.")
    path = Path(database.removeprefix("file:")).resolve()
    if not path.is_file():
        raise BackupError(f"Database file not found: {path}")
    return path
