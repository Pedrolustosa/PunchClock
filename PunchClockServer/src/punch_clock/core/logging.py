import logging
import logging.config
from typing import Any

HANDLER_NAME = "punch_clock_stderr"

LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"

DATE_FORMAT = "%Y-%m-%dT%H:%M:%SZ"

UVICORN_LOGGERS = ("uvicorn", "uvicorn.error")

QUIET_LOGGERS = (
    "aiosqlite",
    "anthropic",
    "httpcore",
    "httpx",
    "multipart",
    "python_multipart",
    "sqlalchemy",
)


def logging_config(level: str) -> dict[str, Any]:
    loggers: dict[str, dict[str, Any]] = {
        name: {"level": level, "handlers": [], "propagate": True} for name in UVICORN_LOGGERS
    }
    loggers["uvicorn.access"] = {
        "level": level,
        "handlers": [],
        "propagate": True,
        "filters": ["access_query"],
    }
    loggers.update(
        {name: {"level": "WARNING", "handlers": [], "propagate": True} for name in QUIET_LOGGERS}
    )
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "utc": {
                "()": "punch_clock.core.utc_formatter.UtcFormatter",
                "format": LOG_FORMAT,
                "datefmt": DATE_FORMAT,
            }
        },
        "filters": {
            "redaction": {"()": "punch_clock.core.log_redaction.RedactionFilter"},
            "access_query": {"()": "punch_clock.core.access_query_filter.AccessQueryFilter"},
        },
        "handlers": {
            HANDLER_NAME: {
                "class": "logging.StreamHandler",
                "stream": "ext://sys.stderr",
                "formatter": "utc",
                "filters": ["redaction"],
                "level": level,
            }
        },
        "loggers": loggers,
        "root": {"level": level, "handlers": [HANDLER_NAME]},
    }


def configure_logging(level: str) -> None:
    root = logging.getLogger()
    foreign = [handler for handler in root.handlers if handler.get_name() != HANDLER_NAME]
    logging.config.dictConfig(logging_config(level))
    for handler in foreign:
        root.addHandler(handler)
