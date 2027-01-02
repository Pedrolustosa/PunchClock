import argparse
import asyncio
import sys
from collections.abc import Sequence
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from punch_clock.core.config import Settings, get_settings
from punch_clock.core.database import get_session_factory
from punch_clock.core.logging import configure_logging
from punch_clock.maintenance.backup_error import BackupError
from punch_clock.maintenance.backup_result import BackupResult
from punch_clock.maintenance.data_purger import DataPurger
from punch_clock.maintenance.database_backup import DatabaseBackup
from punch_clock.maintenance.purge_summary import PurgeSummary
from punch_clock.maintenance.sqlite_location import sqlite_file
from punch_clock.shared.clock import SystemClock

DEFAULT_KEEP = 14


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m punch_clock.maintenance")
    commands = parser.add_subparsers(dest="command", required=True)
    purge = commands.add_parser("purge", help="Delete data past its retention period.")
    purge.add_argument("--dry-run", action="store_true", help="Only count what would be deleted.")
    backup = commands.add_parser("backup", help="Copy the SQLite database and verify the copy.")
    backup.add_argument("--to", required=True, type=Path, help="Folder that receives the copy.")
    backup.add_argument(
        "--keep",
        type=positive,
        default=DEFAULT_KEEP,
        help=f"How many recent copies to keep in the folder (default {DEFAULT_KEEP}).",
    )
    return parser


def positive(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def describe(summary: PurgeSummary) -> str:
    return (
        f"notificações: {summary.notifications}, tokens: {summary.refresh_tokens}, "
        f"auditoria: {summary.audit_logs}"
    )


async def purge(settings: Settings, dry_run: bool) -> PurgeSummary:
    sessions = get_session_factory()
    try:
        return await DataPurger(sessions, settings, SystemClock()).run(dry_run)
    finally:
        await sessions.kw["bind"].dispose()


def describe_backup(result: BackupResult) -> str:
    lines = [
        f"backup: {result.path}",
        f"tamanho: {result.size_bytes} bytes",
        f"verificação: {result.integrity}",
    ]
    lines.extend(f"removido: {item}" for item in result.removed)
    return "\n".join(lines)


def run_backup(settings: Settings, folder: Path, keep: int) -> int:
    try:
        source = sqlite_file(settings.database_url)
        result = DatabaseBackup(SystemClock()).create(source, folder, keep)
    except (BackupError, OSError) as error:
        print(f"Backup failed: {error}", file=sys.stderr)
        return 1
    print(describe_backup(result))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    try:
        settings = get_settings()
    except ValidationError as error:
        print(f"Invalid configuration:\n{error}", file=sys.stderr)
        return 2
    configure_logging(settings.log_level)
    if arguments.command == "backup":
        return run_backup(settings, arguments.to, arguments.keep)
    try:
        summary = asyncio.run(purge(settings, arguments.dry_run))
    except (SQLAlchemyError, OSError) as error:
        print(f"Purge failed: {error}", file=sys.stderr)
        return 1
    print(describe(summary))
    if arguments.dry_run:
        print("simulação: nada foi apagado")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
