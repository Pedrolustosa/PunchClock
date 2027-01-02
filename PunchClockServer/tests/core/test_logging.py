import logging
import os
import re
import secrets
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from punch_clock.core import database
from punch_clock.core.config import Settings, get_settings
from punch_clock.core.logging import HANDLER_NAME, QUIET_LOGGERS, configure_logging
from tests.conftest import SETTINGS_VARIABLES

SERVER_ROOT = Path(__file__).resolve().parents[2]

LINE_PATTERN = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z (DEBUG|INFO|WARNING|ERROR) [\w.]+ .+$"
)

logger = logging.getLogger("punch_clock.tests.logging")


def own_handlers() -> list[logging.Handler]:
    return [handler for handler in logging.getLogger().handlers if handler.name == HANDLER_NAME]


def test_configuring_twice_keeps_a_single_handler(restored_logging, capsys) -> None:
    configure_logging("INFO")
    configure_logging("INFO")

    logger.warning("only once")

    lines = capsys.readouterr().err.splitlines()
    assert [line for line in lines if "only once" in line] == lines
    assert len(lines) == 1
    assert len(own_handlers()) == 1


def test_uvicorn_loggers_have_no_handlers_of_their_own(restored_logging, capsys) -> None:
    configure_logging("INFO")

    logging.getLogger("uvicorn.error").info("server started")

    assert len(capsys.readouterr().err.splitlines()) == 1
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        assert logging.getLogger(name).handlers == []
        assert logging.getLogger(name).propagate is True


def test_line_has_the_utc_time_the_level_and_the_logger(restored_logging, capsys) -> None:
    configure_logging("INFO")

    logger.info("hello")

    [line] = capsys.readouterr().err.splitlines()
    assert LINE_PATTERN.match(line), line
    assert line.endswith(" INFO punch_clock.tests.logging hello")


def test_time_is_written_in_utc() -> None:
    configure_logging("INFO")
    [handler] = own_handlers()
    assert handler.formatter is not None
    record = logging.LogRecord("punch_clock", logging.INFO, __file__, 1, "epoch", None, None)
    record.created = 0

    assert handler.formatter.format(record) == "1970-01-01T00:00:00Z INFO punch_clock epoch"


def test_warning_level_hides_info(restored_logging, capsys) -> None:
    configure_logging(Settings(log_level="warning").log_level)

    logger.info("hidden")
    logger.warning("shown")

    output = capsys.readouterr().err
    assert "hidden" not in output
    assert "WARNING punch_clock.tests.logging shown" in output


def test_debug_level_keeps_library_loggers_quiet(restored_logging, capsys) -> None:
    configure_logging("DEBUG")

    logger.debug("own debug")
    for name in QUIET_LOGGERS:
        logging.getLogger(name).debug("library debug with request data")

    output = capsys.readouterr().err
    assert "own debug" in output
    assert "library debug" not in output


def test_default_level_is_info() -> None:
    assert get_settings().log_level == "INFO"
    assert "LOG_LEVEL" in SETTINGS_VARIABLES


def test_unknown_level_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOG_LEVEL", "verbose")

    with pytest.raises(ValidationError, match="Unknown log level 'verbose'"):
        get_settings()


def test_maintenance_command_stops_on_an_unknown_level() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "punch_clock.maintenance", "purge", "--dry-run"],
        cwd=SERVER_ROOT,
        env={**os.environ, "JWT_SECRET_KEY": secrets.token_urlsafe(48), "LOG_LEVEL": "loud"},
        capture_output=True,
        text=True,
        encoding="utf-8",
    )

    assert result.returncode == 2
    assert "Unknown log level 'loud'" in result.stderr
    assert result.stdout == ""


def test_credentials_in_messages_are_redacted(restored_logging, capsys) -> None:
    configure_logging("INFO")

    logger.warning("Authorization: Bearer abc.def.ghi")
    logger.warning("Cookie: refresh=%s", "refresh-secret-value")
    logger.warning("headers %s", {"authorization": "Basic dXNlcjpwYXNz", "cookie": "a=b"})
    logger.warning("sent bearer xyz.uvw-123 upstream")

    output = capsys.readouterr().err
    assert "abc.def.ghi" not in output
    assert "refresh-secret-value" not in output
    assert "dXNlcjpwYXNz" not in output
    assert "a=b" not in output
    assert "xyz.uvw-123" not in output
    assert "Authorization: [redacted]" in output
    assert "Cookie: [redacted]" in output
    assert "Bearer [redacted]" in output


def test_credentials_in_tracebacks_are_redacted(restored_logging, capsys) -> None:
    configure_logging("INFO")

    try:
        raise ValueError("rejected Authorization: Bearer abc.def.ghi")
    except ValueError:
        logger.exception("call failed")

    output = capsys.readouterr().err
    assert "Traceback" in output
    assert "ValueError: rejected Authorization: [redacted]" in output
    assert "abc.def.ghi" not in output


def test_access_log_leaves_out_the_query(restored_logging, capsys) -> None:
    configure_logging("INFO")

    logging.getLogger("uvicorn.access").info(
        '%s - "%s %s HTTP/%s" %d',
        "127.0.0.1:50000",
        "GET",
        "/api/employees?userId=1&search=Maria",
        "1.1",
        200,
    )

    output = capsys.readouterr().err
    assert '"GET /api/employees HTTP/1.1" 200' in output
    assert "Maria" not in output
    assert "userId" not in output


async def test_database_errors_leave_out_the_sql_parameters(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
    database.get_engine.cache_clear()
    engine = database.get_engine()
    try:
        async with engine.connect() as connection:
            await connection.execute(text("CREATE TABLE people (email TEXT UNIQUE)"))
            insert = text("INSERT INTO people (email) VALUES (:email)")
            await connection.execute(insert, {"email": "maria@example.com"})
            with pytest.raises(IntegrityError) as raised:
                await connection.execute(insert, {"email": "maria@example.com"})
    finally:
        await engine.dispose()
        database.get_engine.cache_clear()

    assert "maria@example.com" not in str(raised.value)
