import re
import sqlite3
from contextlib import closing
from datetime import UTC
from pathlib import Path

from punch_clock.maintenance.backup_error import BackupError
from punch_clock.maintenance.backup_result import BackupResult
from punch_clock.shared.clock import Clock

BACKUP_NAME = re.compile(r"^app-\d{8}-\d{6}\.db$")
REQUIRED_TABLE = "users"


class DatabaseBackup:
    def __init__(self, clock: Clock) -> None:
        self._clock = clock

    def create(self, source: Path, folder: Path, keep: int) -> BackupResult:
        if keep < 1:
            raise BackupError("--keep must be at least 1.")
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"app-{self._clock.now().astimezone(UTC).strftime('%Y%m%d-%H%M%S')}.db"
        try:
            with open(target, "xb"):
                pass
        except FileExistsError as error:
            raise BackupError(f"A backup named {target.name} already exists.") from error
        try:
            self._copy(source, target)
            integrity = self._verify(target)
        except (sqlite3.Error, BackupError) as error:
            target.unlink(missing_ok=True)
            if isinstance(error, BackupError):
                raise
            raise BackupError(f"Backup failed: {error}") from error
        return BackupResult(
            path=target,
            size_bytes=target.stat().st_size,
            integrity=integrity,
            removed=self._prune(folder, keep),
        )

    def _copy(self, source: Path, target: Path) -> None:
        with (
            closing(sqlite3.connect(f"{source.as_uri()}?mode=ro", uri=True)) as origin,
            closing(sqlite3.connect(target)) as copy,
        ):
            origin.backup(copy)

    def _verify(self, target: Path) -> str:
        with closing(sqlite3.connect(f"{target.as_uri()}?mode=ro", uri=True)) as copy:
            integrity = copy.execute("PRAGMA integrity_check").fetchone()[0]
            has_users = copy.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
                (REQUIRED_TABLE,),
            ).fetchone()
        if integrity != "ok":
            raise BackupError(f"The copy failed the integrity check: {integrity}")
        if has_users is None:
            raise BackupError(f"The copy has no '{REQUIRED_TABLE}' table.")
        return integrity

    def _prune(self, folder: Path, keep: int) -> tuple[Path, ...]:
        backups = sorted(
            (item for item in folder.iterdir() if item.is_file() and BACKUP_NAME.match(item.name)),
            key=lambda item: item.name,
            reverse=True,
        )
        removed = tuple(backups[keep:])
        for item in removed:
            item.unlink()
        return removed
