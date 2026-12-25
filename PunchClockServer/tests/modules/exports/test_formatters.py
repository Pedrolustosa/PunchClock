from datetime import date, datetime

import pytest

from punch_clock.modules.exports.domain.export_format import ExportLang
from punch_clock.modules.exports.domain.file_names import (
    balances_file_name,
    monthly_summary_file_name,
    occurrences_file_name,
    timesheet_file_name,
)
from punch_clock.modules.exports.domain.formatters import (
    decimal_hours,
    format_date,
    format_date_time,
    format_decimal,
    format_duration,
    format_month,
    protect_formula,
    safe_file_part,
    to_latin1,
)


@pytest.mark.parametrize(
    ("seconds", "signed", "expected"),
    [
        (29100, False, "8h 05min"),
        (2100, True, "+0h 35min"),
        (-900, True, "-0h 15min"),
        (0, True, "0h 00min"),
        (0, False, "0h 00min"),
        (59, True, "0h 00min"),
        (-36000, True, "-10h 00min"),
    ],
)
def test_formats_durations(seconds: int, signed: bool, expected: str) -> None:
    assert format_duration(seconds, signed=signed) == expected


def test_signed_duration_uses_plain_hyphen() -> None:
    assert format_duration(-900, signed=True).encode("latin-1") == b"-0h 15min"


@pytest.mark.parametrize(
    ("seconds", "expected"), [(29100, 8.0833), (-900, -0.25), (0, 0.0), (3600, 1.0)]
)
def test_converts_to_decimal_hours(seconds: int, expected: float) -> None:
    assert decimal_hours(seconds) == expected


def test_formats_decimals_by_language() -> None:
    assert format_decimal(8.0833, ExportLang.PT) == "8,08"
    assert format_decimal(-0.25, ExportLang.EN) == "-0.25"


def test_formats_dates_by_language() -> None:
    day = date(2026, 11, 3)
    assert format_date(day, ExportLang.PT) == "03/11/2026"
    assert format_date(day, ExportLang.EN) == "2026-11-03"
    assert format_month("2026-11", ExportLang.PT) == "11/2026"
    assert format_month("2026-11", ExportLang.EN) == "2026-11"
    moment = datetime(2026, 12, 24, 9, 5)
    assert format_date_time(moment, ExportLang.PT) == "24/12/2026 09:05"
    assert format_date_time(moment, ExportLang.EN) == "2026-12-24 09:05"


@pytest.mark.parametrize("text", ["=SUM(A1)", "+1", "-2", "@x", "\tcmd", "\rcmd"])
def test_protects_text_that_starts_a_formula(text: str) -> None:
    assert protect_formula(text) == f"'{text}"


@pytest.mark.parametrize("text", ["Ana", "1+1", "a=b", "", "'=1"])
def test_keeps_safe_text(text: str) -> None:
    assert protect_formula(text) == text


def test_replaces_characters_outside_latin1() -> None:
    assert to_latin1("08:00–17:00 — ação − 1 ✓") == "08:00-17:00 - ação - 1 ?"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("José da Silva/../x", "jose-da-silvax"),
        ("  Conceição   Araújo  ", "conceicao-araujo"),
        ("=1+1", "11"),
        ("Ñandú_Ü@#$", "nanduu"),
    ],
)
def test_builds_safe_file_parts(text: str, expected: str) -> None:
    assert safe_file_part(text) == expected


def test_limits_the_name_to_forty_characters() -> None:
    name = safe_file_part("Maria " * 20, 40)
    assert len(name) <= 40
    assert not name.endswith("-")
    assert name.startswith("maria-maria")


@pytest.mark.parametrize(
    ("lang", "expected"),
    [
        (ExportLang.PT, "espelho-de-ponto_jose-da-conceicao_2026-11.pdf"),
        (ExportLang.EN, "timesheet_jose-da-conceicao_2026-11.pdf"),
    ],
)
def test_names_timesheet_files(lang: ExportLang, expected: str) -> None:
    assert timesheet_file_name(lang, "José da Conceição", "2026-11", "pdf") == expected


def test_timesheet_file_name_falls_back_when_name_has_no_letters() -> None:
    assert timesheet_file_name(ExportLang.EN, "???", "2026-11", "csv") == (
        "timesheet_employee_2026-11.csv"
    )


def test_names_report_files() -> None:
    first, last = date(2026, 11, 1), date(2026, 11, 30)
    assert monthly_summary_file_name(ExportLang.PT, "2026-11", "xlsx") == (
        "resumo-mensal_2026-11.xlsx"
    )
    assert monthly_summary_file_name(ExportLang.EN, "2026-11", "csv") == (
        "monthly-summary_2026-11.csv"
    )
    assert occurrences_file_name(ExportLang.PT, first, last, "pdf") == (
        "ocorrencias_2026-11-01_a_2026-11-30.pdf"
    )
    assert occurrences_file_name(ExportLang.EN, first, last, "pdf") == (
        "occurrences_2026-11-01_to_2026-11-30.pdf"
    )
    assert balances_file_name(ExportLang.PT, date(2026, 12, 24), "csv") == (
        "saldos-banco-de-horas_2026-12-24.csv"
    )
    assert balances_file_name(ExportLang.EN, date(2026, 12, 24), "xlsx") == (
        "hour-bank-balances_2026-12-24.xlsx"
    )
