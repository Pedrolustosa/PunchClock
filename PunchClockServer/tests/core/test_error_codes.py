import importlib
import inspect
import json
import pkgutil
import re
from collections.abc import Iterator, Sequence
from datetime import date
from pathlib import Path
from typing import get_type_hints

import httpx
import pytest
from fastapi import FastAPI

import punch_clock.modules
import punch_clock.shared
from punch_clock.core.errors import register_exception_handlers
from punch_clock.modules.adjustments.domain.exceptions import (
    AdjustmentAlreadyDecidedError,
    AdjustmentNotPendingError,
)
from punch_clock.modules.inconsistencies.domain.exceptions import (
    ExplainerDisabledError,
    ExplanationUnavailableError,
)
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.reports.application.handlers.occurrences_handler import (
    MAX_PERIOD_DAYS,
    check_period,
)
from punch_clock.modules.reports.domain.exceptions import ReportPeriodTooLongError
from punch_clock.modules.users.domain.exceptions import EmailAlreadyRegisteredError
from punch_clock.shared.exceptions import (
    AppError,
    BusinessRuleError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)
from punch_clock.shared.month_lock import MonthClosedError
from punch_clock.shared.team_access import NotInTeamError

CODE_FORMAT = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$")
PLACEHOLDER = re.compile(r"\{\{\s*(\w+)\s*\}\}")
I18N_FOLDER = Path(__file__).resolve().parents[3] / "PunchClockClient" / "public" / "i18n"
LANGUAGES = ("pt", "en")


def import_application_modules() -> None:
    for package in (punch_clock.modules, punch_clock.shared):
        for info in pkgutil.walk_packages(package.__path__, f"{package.__name__}."):
            if not info.name.endswith("__main__"):
                importlib.import_module(info.name)


def subclasses(base: type[AppError]) -> Iterator[type[AppError]]:
    for subclass in base.__subclasses__():
        yield subclass
        yield from subclasses(subclass)


def application_errors() -> list[type[AppError]]:
    import_application_modules()
    found = {AppError, *subclasses(AppError)}
    return sorted(
        (error for error in found if error.__module__.startswith("punch_clock.")),
        key=lambda error: f"{error.__module__}.{error.__qualname__}",
    )


ERRORS = application_errors()


def translation(messages: dict, code: str) -> str | None:
    node: object = messages.get("errors", {}).get("code", {})
    for part in code.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node if isinstance(node, str) else None


def test_discovery_finds_the_exceptions_of_every_module() -> None:
    modules = {
        error.__module__.split(".")[2] for error in ERRORS if ".modules." in error.__module__
    }

    assert len(ERRORS) > 100
    assert {"adjustments", "auth", "reports", "users", "inconsistencies"} <= modules
    assert {MonthClosedError, NotInTeamError, AdjustmentAlreadyDecidedError} <= set(ERRORS)


@pytest.mark.parametrize("error", ERRORS, ids=lambda error: error.__name__)
def test_every_exception_declares_its_own_code(error: type[AppError]) -> None:
    assert "code" in vars(error), f"{error.__name__} must declare its own code"
    assert CODE_FORMAT.fullmatch(error.code), error.code


def test_codes_are_unique() -> None:
    owners: dict[str, list[str]] = {}
    for error in ERRORS:
        owners.setdefault(error.code, []).append(error.__name__)

    assert {code: names for code, names in owners.items() if len(names) > 1} == {}


def test_generic_types_keep_their_base_codes() -> None:
    assert BusinessRuleError.code == "error.business_rule"
    assert ForbiddenError.code == "error.forbidden"
    assert NotFoundError.code == "error.not_found"
    assert ConflictError.code == "error.conflict"


@pytest.fixture(scope="module")
def messages() -> dict[str, dict]:
    if not I18N_FOLDER.is_dir():
        pytest.skip(f"client translations not found at {I18N_FOLDER}; backend checked out alone")
    return {
        language: json.loads((I18N_FOLDER / f"{language}.json").read_text(encoding="utf-8"))
        for language in LANGUAGES
    }


@pytest.mark.parametrize("error", ERRORS, ids=lambda error: error.__name__)
def test_every_code_is_translated_in_both_languages(
    error: type[AppError], messages: dict[str, dict]
) -> None:
    texts = {language: translation(messages[language], error.code) for language in LANGUAGES}

    assert all(texts.values()), f"errors.code.{error.code} is missing: {texts}"
    placeholders = {
        language: set(PLACEHOLDER.findall(text or "")) for language, text in texts.items()
    }
    assert placeholders["pt"] == placeholders["en"], error.code


SAMPLE_VALUES: dict[object, object] = {
    int: 7,
    str: "2026-05",
    date: date(2026, 1, 1),
    PunchType: PunchType.ENTRY,
    Sequence[PunchType]: (PunchType.EXIT,),
    Sequence[str]: ("2026-04", "2026-05"),
}


def sample(error: type[AppError]) -> AppError:
    hints = get_type_hints(error.__init__)
    values = {
        name: SAMPLE_VALUES[hints[name]]
        for name, parameter in inspect.signature(error.__init__).parameters.items()
        if name != "self" and parameter.default is inspect.Parameter.empty
    }
    return error(**values)


@pytest.mark.parametrize("error", ERRORS, ids=lambda error: error.__name__)
def test_server_messages_are_in_english(error: type[AppError]) -> None:
    assert sample(error).message.isascii(), sample(error).message


@pytest.mark.parametrize("error", ERRORS, ids=lambda error: error.__name__)
def test_params_fill_every_translation_placeholder(
    error: type[AppError], messages: dict[str, dict]
) -> None:
    instance = sample(error)
    text = translation(messages["en"], error.code) or ""

    assert set(PLACEHOLDER.findall(text)) <= set(instance.params), error.code
    assert all(isinstance(value, int | str) for value in instance.params.values())


def build_app() -> FastAPI:
    app = FastAPI()
    register_exception_handlers(app)
    raised: dict[str, AppError] = {
        "decided": AdjustmentAlreadyDecidedError(),
        "cancelled": AdjustmentNotPendingError(),
        "closed": MonthClosedError("2026-05"),
        "team": NotInTeamError(),
        "email": EmailAlreadyRegisteredError(),
        "period": ReportPeriodTooLongError(MAX_PERIOD_DAYS),
        "generic": BusinessRuleError("Something specific went wrong."),
        "disabled": ExplainerDisabledError(),
        "unavailable": ExplanationUnavailableError(),
    }

    @app.get("/raise/{name}")
    async def fail(name: str) -> None:
        raise raised[name]

    return app


async def problem(name: str) -> httpx.Response:
    transport = httpx.ASGITransport(app=build_app())
    async with httpx.AsyncClient(transport=transport, base_url="https://test") as client:
        return await client.get(f"/raise/{name}")


@pytest.mark.parametrize(
    ("name", "status", "code"),
    [
        ("decided", 400, "adjustment.already_decided"),
        ("cancelled", 400, "adjustment.not_pending"),
        ("team", 403, "team.not_member"),
        ("closed", 409, "month.closed"),
        ("email", 409, "user.email_taken"),
        ("generic", 400, "error.business_rule"),
        ("disabled", 400, "inconsistency.explainer_disabled"),
        ("unavailable", 503, "inconsistency.explanation_unavailable"),
    ],
)
async def test_problem_details_carry_the_code_and_keep_the_old_fields(
    name: str, status: int, code: str
) -> None:
    response = await problem(name)
    body = response.json()

    assert response.status_code == status
    assert response.headers["content-type"] == "application/problem+json"
    assert body["status"] == status
    assert body["type"] == "about:blank"
    assert body["title"]
    assert body["detail"]
    assert body["code"] == code


async def test_decided_adjustment_keeps_its_english_detail() -> None:
    body = (await problem("decided")).json()

    assert body["detail"] == "Only pending requests can be decided."
    assert "params" not in body


async def test_field_errors_and_params_are_both_sent() -> None:
    body = (await problem("closed")).json()

    assert body["params"] == {"month": "2026-05"}
    assert body["errors"] == [
        {"field": "month", "message": "The month 2026-05 is closed and cannot be changed."}
    ]


async def test_period_limit_sends_the_number_of_days() -> None:
    body = (await problem("period")).json()

    assert body == {
        "type": "about:blank",
        "title": "Bad Request",
        "status": 400,
        "detail": "The period cannot exceed 93 days.",
        "code": "report.period_too_long",
        "params": {"maxDays": 93},
        "errors": [{"field": "dateTo", "message": "The period cannot exceed 93 days."}],
    }


def test_the_occurrences_report_raises_the_period_limit() -> None:
    with pytest.raises(ReportPeriodTooLongError) as error:
        check_period(date(2026, 1, 1), date(2026, 4, 30), date(2026, 5, 1))

    assert error.value.code == "report.period_too_long"
    assert error.value.params == {"maxDays": 93}


def test_the_two_former_portuguese_messages_are_in_english() -> None:
    assert NotInTeamError().message == "The employee is not on your team."
    assert ExplainerDisabledError().message == "AI explanation is not enabled."
