from datetime import date

import pytest
from pydantic import ValidationError

from punch_clock.modules.timesheets.application.requests.timesheet_query_params import (
    TimesheetQueryParams,
)
from punch_clock.modules.timesheets.domain.exceptions import InvalidMonthError
from punch_clock.modules.timesheets.domain.month_period import MonthPeriod
from punch_clock.shared.exceptions import BusinessRuleError


@pytest.mark.parametrize(
    ("value", "days", "last_day"),
    [
        ("2026-12", 31, date(2026, 12, 31)),
        ("2028-02", 29, date(2028, 2, 29)),
        ("2026-02", 28, date(2026, 2, 28)),
        ("2026-04", 30, date(2026, 4, 30)),
    ],
)
def test_month_has_one_entry_per_calendar_day(value: str, days: int, last_day: date) -> None:
    period = MonthPeriod.parse(value)

    assert len(period.days()) == days
    assert period.days()[0] == period.first_day
    assert period.days()[-1] == last_day == period.last_day
    assert str(period) == value


@pytest.mark.parametrize(
    "value", ["2026-13", "2026-00", "26-12", "2026-1", "2026/12", "", "0000-01"]
)
def test_invalid_month_is_rejected(value: str) -> None:
    with pytest.raises(InvalidMonthError) as error:
        MonthPeriod.parse(value)

    assert isinstance(error.value, BusinessRuleError)


def test_period_containing_a_date() -> None:
    assert MonthPeriod.containing(date(2026, 12, 23)) == MonthPeriod(2026, 12)


def test_query_params_accept_missing_month() -> None:
    assert TimesheetQueryParams.model_validate({}).month is None
    assert TimesheetQueryParams.model_validate({"month": "2026-12"}).month == "2026-12"


@pytest.mark.parametrize("value", ["2026-13", "2026-00", "26-12", "2026-12-01"])
def test_query_params_reject_invalid_month(value: str) -> None:
    with pytest.raises(ValidationError):
        TimesheetQueryParams.model_validate({"month": value})
