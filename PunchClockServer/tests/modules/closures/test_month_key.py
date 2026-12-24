from datetime import date

import pytest
from pydantic import ValidationError

from punch_clock.modules.closures.application.requests.close_month_request import (
    CloseMonthRequest,
)
from punch_clock.modules.closures.domain.month_key import (
    has_ended,
    is_valid_month,
    month_bounds,
    month_of,
    months_between,
)


@pytest.mark.parametrize("month", ["2026-01", "2026-12", "1999-09"])
def test_accepts_year_and_month(month: str) -> None:
    assert is_valid_month(month)


@pytest.mark.parametrize("month", ["2026-13", "2026-00", "2026-1", "26-01", "2026/01", ""])
def test_rejects_invalid_months(month: str) -> None:
    assert not is_valid_month(month)
    with pytest.raises(ValueError):
        month_bounds(month)


def test_request_rejects_month_thirteen() -> None:
    with pytest.raises(ValidationError):
        CloseMonthRequest(month="2026-13")


def test_bounds_give_first_and_last_day() -> None:
    assert month_bounds("2026-11") == (date(2026, 11, 1), date(2026, 11, 30))
    assert month_bounds("2026-12") == (date(2026, 12, 1), date(2026, 12, 31))


def test_february_of_leap_year_ends_on_twenty_ninth() -> None:
    assert month_bounds("2028-02") == (date(2028, 2, 1), date(2028, 2, 29))


def test_month_of_formats_with_leading_zero() -> None:
    assert month_of(date(2026, 3, 9)) == "2026-03"


def test_months_between_crosses_year() -> None:
    assert months_between(date(2026, 11, 30), date(2027, 1, 2)) == [
        "2026-11",
        "2026-12",
        "2027-01",
    ]


def test_month_has_ended_only_before_current_month() -> None:
    today = date(2026, 12, 24)
    assert has_ended("2026-11", today)
    assert not has_ended("2026-12", today)
    assert not has_ended("2027-01", today)
