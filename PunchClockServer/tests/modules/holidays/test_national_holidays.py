from datetime import date

import pytest

from punch_clock.modules.holidays.domain.national_holidays import national_holidays


def test_national_holidays_of_2026_are_sorted_by_date() -> None:
    holidays = national_holidays(2026)

    assert [day for day, _ in holidays] == [
        date(2026, 1, 1),
        date(2026, 4, 3),
        date(2026, 4, 21),
        date(2026, 5, 1),
        date(2026, 9, 7),
        date(2026, 10, 12),
        date(2026, 11, 2),
        date(2026, 11, 15),
        date(2026, 11, 20),
        date(2026, 12, 25),
    ]
    assert dict(holidays)[date(2026, 4, 3)] == "Sexta-feira Santa"
    assert dict(holidays)[date(2026, 12, 25)] == "Natal"


@pytest.mark.parametrize(
    ("year", "good_friday"),
    [
        (2025, date(2025, 4, 18)),
        (2026, date(2026, 4, 3)),
        (2027, date(2027, 3, 26)),
        (2028, date(2028, 4, 14)),
    ],
)
def test_good_friday_is_two_days_before_easter(year: int, good_friday: date) -> None:
    assert dict(national_holidays(year))[good_friday] == "Sexta-feira Santa"
