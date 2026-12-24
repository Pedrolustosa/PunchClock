from datetime import date
from uuid import uuid4

from punch_clock.modules.reports.domain.employee_day import EmployeeDay
from punch_clock.modules.reports.domain.occurrences import OccurrenceType, extract_occurrences

ANA = uuid4()
BIA = uuid4()
FROM = date(2026, 11, 1)
TO = date(2026, 11, 30)


def day(
    on: date,
    user_id=ANA,
    name: str = "Ana",
    late: int = 0,
    early: int = 0,
    absent: bool = False,
    incomplete: bool = False,
) -> EmployeeDay:
    return EmployeeDay(
        day=on,
        weekday="Monday",
        user_id=user_id,
        full_name=name,
        expected_seconds=28800,
        late_seconds=late,
        early_leave_seconds=early,
        is_unjustified_absence=absent,
        is_incomplete=incomplete,
    )


def test_absence_uses_expected_seconds() -> None:
    [occurrence] = extract_occurrences([day(date(2026, 11, 2), absent=True)], FROM, TO)

    assert occurrence.type == OccurrenceType.UNJUSTIFIED_ABSENCE
    assert occurrence.value_seconds == 28800
    assert (occurrence.day, occurrence.user_id, occurrence.full_name) == (
        date(2026, 11, 2),
        ANA,
        "Ana",
    )


def test_late_and_early_leave_on_same_day_give_two_occurrences() -> None:
    result = extract_occurrences([day(date(2026, 11, 3), late=900, early=1800)], FROM, TO)

    assert [(item.type, item.value_seconds) for item in result] == [
        (OccurrenceType.LATE, 900),
        (OccurrenceType.EARLY_LEAVE, 1800),
    ]


def test_incomplete_day_has_no_value() -> None:
    [occurrence] = extract_occurrences([day(date(2026, 11, 4), incomplete=True)], FROM, TO)

    assert occurrence.type == OccurrenceType.INCOMPLETE_DAY
    assert occurrence.value_seconds is None


def test_days_without_issues_or_outside_period_are_dropped() -> None:
    days = [
        day(date(2026, 10, 31), absent=True),
        day(date(2026, 11, 5)),
        day(date(2026, 12, 1), late=60),
    ]

    assert extract_occurrences(days, FROM, TO) == []


def test_orders_by_date_desc_then_name_then_type() -> None:
    days = [
        day(date(2026, 11, 2), late=60, incomplete=True),
        day(date(2026, 11, 10), user_id=BIA, name="Bia", absent=True),
        day(date(2026, 11, 10), late=30),
        day(date(2026, 11, 2), user_id=BIA, name="bia", early=10),
    ]

    result = extract_occurrences(days, FROM, TO)

    assert [(item.day.day, item.full_name, item.type) for item in result] == [
        (10, "Ana", OccurrenceType.LATE),
        (10, "Bia", OccurrenceType.UNJUSTIFIED_ABSENCE),
        (2, "Ana", OccurrenceType.LATE),
        (2, "Ana", OccurrenceType.INCOMPLETE_DAY),
        (2, "bia", OccurrenceType.EARLY_LEAVE),
    ]
