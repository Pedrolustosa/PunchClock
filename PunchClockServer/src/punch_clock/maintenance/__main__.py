import argparse
import asyncio
import sys
from collections.abc import Sequence

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from punch_clock.core.config import Settings, get_settings
from punch_clock.core.database import get_session_factory
from punch_clock.maintenance.data_purger import DataPurger
from punch_clock.maintenance.purge_summary import PurgeSummary
from punch_clock.shared.clock import SystemClock


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m punch_clock.maintenance")
    commands = parser.add_subparsers(dest="command", required=True)
    purge = commands.add_parser("purge", help="Delete data past its retention period.")
    purge.add_argument("--dry-run", action="store_true", help="Only count what would be deleted.")
    return parser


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


def main(argv: Sequence[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    try:
        settings = get_settings()
    except ValidationError as error:
        print(f"Invalid configuration:\n{error}", file=sys.stderr)
        return 2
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
