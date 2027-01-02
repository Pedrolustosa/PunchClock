import argparse
import asyncio
import sys
from collections.abc import Sequence
from pathlib import Path
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from punch_clock.core.config import Settings, get_settings
from punch_clock.core.database import get_session_factory
from punch_clock.core.logging import configure_logging
from punch_clock.maintenance.anonymization_summary import AnonymizationSummary
from punch_clock.maintenance.backup_error import BackupError
from punch_clock.maintenance.backup_result import BackupResult
from punch_clock.maintenance.data_purger import DataPurger
from punch_clock.maintenance.database_backup import DatabaseBackup
from punch_clock.maintenance.employee_anonymizer import EmployeeAnonymizer
from punch_clock.maintenance.purge_summary import PurgeSummary
from punch_clock.maintenance.sqlite_location import sqlite_file
from punch_clock.modules.users.application.dtos.anonymization_result_dto import (
    AnonymizationResultDto,
)
from punch_clock.modules.users.domain.anonymization_reason import AnonymizationReason
from punch_clock.modules.users.domain.exceptions import UserAnonymizedError
from punch_clock.shared.clock import SystemClock
from punch_clock.shared.exceptions import AppError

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
    anonymize = commands.add_parser(
        "anonymize", help="Irreversibly anonymize inactive former employees."
    )
    target = anonymize.add_mutually_exclusive_group(required=True)
    target.add_argument("--user", type=UUID, help="Id of the employee to anonymize.")
    target.add_argument(
        "--inactive-for-days",
        type=non_negative,
        help="Anonymize every eligible employee whose last activity is older than this.",
    )
    anonymize.add_argument(
        "--reason", required=True, choices=[reason.value for reason in AnonymizationReason]
    )
    anonymize.add_argument(
        "--override-retention",
        action="store_true",
        help="Ignore the retention period. Only with --user and --reason DataSubjectRequest.",
    )
    anonymize.add_argument("--dry-run", action="store_true", help="Show what would change.")
    return parser


def non_negative(value: str) -> int:
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("must be at least 0")
    return number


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


def describe_anonymization(user_id: UUID, result: AnonymizationResultDto) -> str:
    lines = [f"anonimizado: {user_id}"]
    if result.retention_overridden:
        lines.append("prazo de retenção ignorado: pedido do titular")
    lines.extend(f"{table}: {rows}" for table, rows in sorted(result.tables.items()))
    return "\n".join(lines)


async def anonymize_one(anonymizer: EmployeeAnonymizer, arguments: argparse.Namespace) -> int:
    try:
        result = await anonymizer.anonymize(
            arguments.user,
            AnonymizationReason(arguments.reason),
            arguments.override_retention,
            arguments.dry_run,
        )
    except UserAnonymizedError:
        print(f"ignorado: {arguments.user} já anonimizado")
        return 0
    except AppError as error:
        print(f"Anonymization refused ({error.code}): {error.message}", file=sys.stderr)
        return 1
    print(describe_anonymization(arguments.user, result))
    return 0


async def anonymize_batch(anonymizer: EmployeeAnonymizer, arguments: argparse.Namespace) -> int:
    summary: AnonymizationSummary = await anonymizer.anonymize_inactive(
        arguments.inactive_for_days, AnonymizationReason(arguments.reason), arguments.dry_run
    )
    print(summary.describe())
    return 0


async def anonymize(settings: Settings, arguments: argparse.Namespace) -> int:
    sessions = get_session_factory()
    anonymizer = EmployeeAnonymizer(sessions, settings, SystemClock())
    try:
        if arguments.user is not None:
            return await anonymize_one(anonymizer, arguments)
        return await anonymize_batch(anonymizer, arguments)
    finally:
        await sessions.kw["bind"].dispose()


def run_anonymize(settings: Settings, arguments: argparse.Namespace) -> int:
    try:
        code = asyncio.run(anonymize(settings, arguments))
    except (SQLAlchemyError, OSError) as error:
        print(f"Anonymization failed: {type(error).__name__}", file=sys.stderr)
        return 1
    if arguments.dry_run:
        print("simulação: nada foi gravado")
    return code


def override_allowed(arguments: argparse.Namespace) -> bool:
    if not arguments.override_retention:
        return True
    return (
        arguments.user is not None
        and arguments.reason == AnonymizationReason.DATA_SUBJECT_REQUEST.value
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    arguments = parser.parse_args(argv)
    if arguments.command == "anonymize" and not override_allowed(arguments):
        parser.error("--override-retention needs --user and --reason DataSubjectRequest")
    try:
        settings = get_settings()
    except ValidationError as error:
        print(f"Invalid configuration:\n{error}", file=sys.stderr)
        return 2
    configure_logging(settings.log_level)
    if arguments.command == "backup":
        return run_backup(settings, arguments.to, arguments.keep)
    if arguments.command == "anonymize":
        return run_anonymize(settings, arguments)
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
