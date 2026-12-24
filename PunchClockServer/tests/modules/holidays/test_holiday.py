from datetime import date

import pytest
from pydantic import ValidationError

from punch_clock.modules.holidays.application.requests.create_holiday_request import (
    CreateHolidayRequest,
)
from punch_clock.modules.holidays.application.requests.import_national_request import (
    ImportNationalHolidaysRequest,
)
from punch_clock.modules.holidays.application.requests.list_holidays_params import (
    ListHolidaysParams,
)
from punch_clock.modules.holidays.domain.exceptions import InvalidHolidayError
from punch_clock.modules.holidays.domain.holiday_kind import HolidayKind
from tests.modules.holidays.helpers import make_holiday


@pytest.mark.parametrize("name", ["AB", "A" * 81, " Natal", "Natal "])
def test_holiday_rejects_invalid_name(name: str) -> None:
    with pytest.raises(InvalidHolidayError):
        make_holiday(date(2026, 12, 25), name=name)


@pytest.mark.parametrize("day", [date(1999, 12, 31), date(2101, 1, 1)])
def test_holiday_rejects_date_out_of_range(day: date) -> None:
    with pytest.raises(InvalidHolidayError):
        make_holiday(day)


@pytest.mark.parametrize("day", [date(2000, 1, 1), date(2100, 12, 31)])
def test_holiday_accepts_range_limits(day: date) -> None:
    assert make_holiday(day).date == day


def test_request_trims_name() -> None:
    request = CreateHolidayRequest.model_validate(
        {"date": "2026-12-24", "name": "  Recesso  ", "kind": "Company"}
    )

    assert request.name == "Recesso"
    assert request.kind == HolidayKind.COMPANY


@pytest.mark.parametrize("name", ["AB", " AB ", "A" * 81])
def test_request_rejects_name_length(name: str) -> None:
    with pytest.raises(ValidationError):
        CreateHolidayRequest.model_validate({"date": "2026-12-24", "name": name, "kind": "Company"})


def test_request_rejects_unknown_kind() -> None:
    with pytest.raises(ValidationError):
        CreateHolidayRequest.model_validate(
            {"date": "2026-12-24", "name": "Recesso", "kind": "Municipal"}
        )


@pytest.mark.parametrize("year", [1999, 2101])
def test_year_out_of_range_is_rejected(year: int) -> None:
    with pytest.raises(ValidationError):
        ImportNationalHolidaysRequest.model_validate({"year": year})
    with pytest.raises(ValidationError):
        ListHolidaysParams.model_validate({"year": year})


def test_list_params_year_is_optional() -> None:
    assert ListHolidaysParams.model_validate({}).year is None
