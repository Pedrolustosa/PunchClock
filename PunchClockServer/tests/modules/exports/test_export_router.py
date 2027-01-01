from datetime import date

import pytest
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError

from punch_clock.main import app
from punch_clock.modules.exports.api.router import content_disposition, file_response, router
from punch_clock.modules.exports.application.dtos.exported_file import ExportedFile
from punch_clock.modules.exports.application.requests.balances_export_params import (
    BalancesExportParams,
)
from punch_clock.modules.exports.application.requests.monthly_summary_export_params import (
    MonthlySummaryExportParams,
)
from punch_clock.modules.exports.application.requests.occurrences_export_params import (
    OccurrencesExportParams,
)
from punch_clock.modules.exports.application.requests.timesheet_export_params import (
    TimesheetExportParams,
)
from punch_clock.modules.exports.domain.export_format import ExportFormat, ExportLang


def test_routes_are_get_and_me_comes_first() -> None:
    routes = [(sorted(route.methods), route.path) for route in router.routes]

    assert routes == [
        (["GET"], "/api/exports/timesheet/me"),
        (["GET"], "/api/exports/timesheet/{user_id}"),
        (["GET"], "/api/exports/reports/monthly-summary"),
        (["GET"], "/api/exports/reports/occurrences"),
        (["GET"], "/api/exports/reports/hour-bank-balances"),
    ]


def test_only_own_timesheet_is_open_to_every_user() -> None:
    guarded = {route.path: bool(route.dependencies) for route in router.routes}

    assert guarded == {
        "/api/exports/timesheet/me": False,
        "/api/exports/timesheet/{user_id}": True,
        "/api/exports/reports/monthly-summary": True,
        "/api/exports/reports/occurrences": True,
        "/api/exports/reports/hour-bank-balances": True,
    }


def test_params_default_to_portuguese() -> None:
    params = TimesheetExportParams.model_validate({"format": "pdf"})

    assert (params.format, params.lang, params.month) == (ExportFormat.PDF, ExportLang.PT, None)


@pytest.mark.parametrize(
    "values",
    [
        {"format": "docx"},
        {"format": "pdf", "lang": "es"},
        {},
        {"format": "csv", "month": "2026-13"},
    ],
)
def test_unknown_format_or_language_is_rejected(values: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        TimesheetExportParams.model_validate(values)


def test_report_params_reuse_report_filters() -> None:
    monthly = MonthlySummaryExportParams.model_validate(
        {"month": "2026-11", "format": "xlsx", "lang": "en", "sortBy": "late", "search": "  a "}
    )
    occurrences = OccurrencesExportParams.model_validate(
        {
            "dateFrom": "2026-11-01",
            "dateTo": "2026-11-30",
            "types": ["Late"],
            "format": "csv",
            "page": 2,
        }
    )
    balances = BalancesExportParams.model_validate({"format": "pdf", "status": "inactive"})

    assert (monthly.sort_by, monthly.search, monthly.lang) == ("late", "a", ExportLang.EN)
    assert (occurrences.date_from, occurrences.types) == (date(2026, 11, 1), ["Late"])
    assert not hasattr(occurrences, "page")
    assert balances.status == "inactive"
    with pytest.raises(ValidationError):
        OccurrencesExportParams.model_validate({"dateFrom": "2026-11-01", "format": "csv"})


def test_content_disposition_has_ascii_and_utf8_names() -> None:
    header = content_disposition("espelho-de-ponto_jose_2026-11.pdf")

    assert header == (
        'attachment; filename="espelho-de-ponto_jose_2026-11.pdf"; '
        "filename*=UTF-8''espelho-de-ponto_jose_2026-11.pdf"
    )
    assert "filename*=UTF-8''rel%C3%B3rio.csv" in content_disposition("relório.csv")
    assert 'filename="relrio.csv"' in content_disposition("relório.csv")


def test_file_response_sets_type_and_cache_headers() -> None:
    response = file_response(
        ExportedFile(content=b"a;b", content_type="text/csv; charset=utf-8", file_name="x.csv")
    )

    assert response.body == b"a;b"
    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["content-disposition"].startswith('attachment; filename="x.csv"')


def test_cors_exposes_content_disposition() -> None:
    cors = next(item for item in app.user_middleware if item.cls is CORSMiddleware)

    assert cors.kwargs["expose_headers"] == ["Content-Disposition", "Retry-After"]
    assert cors.kwargs["allow_headers"] == ["*"]
