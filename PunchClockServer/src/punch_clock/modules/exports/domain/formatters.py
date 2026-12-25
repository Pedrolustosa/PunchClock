import re
import unicodedata
from datetime import date, datetime

from punch_clock.modules.exports.domain.export_format import ExportLang

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
MAX_NAME_LENGTH = 40
LATIN1_REPLACEMENTS = str.maketrans(
    {
        "\u2013": "-",
        "\u2014": "-",
        "\u2212": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2026": "...",
        "\u00a0": " ",
    }
)
DATE_FORMATS: dict[ExportLang, str] = {ExportLang.PT: "%d/%m/%Y", ExportLang.EN: "%Y-%m-%d"}
MONTH_FORMATS: dict[ExportLang, str] = {ExportLang.PT: "%m/%Y", ExportLang.EN: "%Y-%m"}


def format_duration(seconds: int, signed: bool = False) -> str:
    total_minutes = abs(seconds) // 60
    hours, minutes = divmod(total_minutes, 60)
    sign = ""
    if signed and total_minutes > 0:
        sign = "+" if seconds > 0 else "-"
    return f"{sign}{hours}h {minutes:02d}min"


def exact_hours(seconds: int) -> float:
    return seconds / 3600


def decimal_hours(seconds: int) -> float:
    return round(exact_hours(seconds), 4)


def format_decimal(value: float, lang: ExportLang) -> str:
    text = f"{value:.2f}"
    return text.replace(".", ",") if lang == ExportLang.PT else text


def format_date(day: date, lang: ExportLang) -> str:
    return day.strftime(DATE_FORMATS[lang])


def format_month(month: str, lang: ExportLang) -> str:
    return datetime.strptime(month, "%Y-%m").strftime(MONTH_FORMATS[lang])


def format_date_time(moment: datetime, lang: ExportLang) -> str:
    return f"{format_date(moment.date(), lang)} {moment:%H:%M}"


def protect_formula(text: str) -> str:
    return f"'{text}" if text.startswith(FORMULA_PREFIXES) else text


def to_latin1(text: str) -> str:
    return text.translate(LATIN1_REPLACEMENTS).encode("latin-1", errors="replace").decode("latin-1")


def safe_file_part(text: str, max_length: int | None = None) -> str:
    ascii_text = (
        unicodedata.normalize("NFKD", text).encode("ascii", errors="ignore").decode("ascii")
    )
    slug = re.sub(r"\s+", "-", ascii_text.strip().lower())
    slug = re.sub(r"[^a-z0-9-]", "", slug)
    slug = re.sub(r"-{2,}", "-", slug).strip("-")
    if max_length is not None:
        slug = slug[:max_length].rstrip("-")
    return slug
