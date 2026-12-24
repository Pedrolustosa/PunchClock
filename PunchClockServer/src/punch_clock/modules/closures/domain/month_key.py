import re
from calendar import monthrange
from datetime import date

MONTH_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"

_MONTH_REGEX = re.compile(MONTH_PATTERN)


def is_valid_month(month: str) -> bool:
    return bool(_MONTH_REGEX.match(month))


def month_bounds(month: str) -> tuple[date, date]:
    if not is_valid_month(month):
        raise ValueError(f"Invalid month '{month}'. Use YYYY-MM.")
    year, number = int(month[:4]), int(month[5:])
    return date(year, number, 1), date(year, number, monthrange(year, number)[1])


def month_of(day: date) -> str:
    return f"{day.year:04d}-{day.month:02d}"


def months_between(start: date, end: date) -> list[str]:
    months: list[str] = []
    year, number = start.year, start.month
    while (year, number) <= (end.year, end.month):
        months.append(f"{year:04d}-{number:02d}")
        year, number = (year + 1, 1) if number == 12 else (year, number + 1)
    return months


def has_ended(month: str, today: date) -> bool:
    return month_bounds(month)[1] < date(today.year, today.month, 1)
