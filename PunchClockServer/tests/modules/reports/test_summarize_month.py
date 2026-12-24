from uuid import UUID, uuid4

import pytest

from punch_clock.modules.reports.domain.monthly_summary import MonthlySummaryRow, summarize_month
from punch_clock.modules.reports.domain.monthly_summary_sort import MonthlySummarySort
from punch_clock.modules.reports.domain.sort_direction import SortDirection


def row(
    name: str, value: int = 0, user_id: UUID | None = None, **changes: int
) -> MonthlySummaryRow:
    values = {
        "expected_seconds": value,
        "worked_seconds": value,
        "balance_seconds": value,
        "overtime_seconds": value,
        "deficit_seconds": value,
        "late_seconds": value,
        "early_leave_seconds": value,
        "unjustified_absence_days": value,
        "incomplete_days": value,
        "days_with_records": value,
        **changes,
    }
    return MonthlySummaryRow(user_id=user_id or uuid4(), full_name=name, **values)


def test_totals_sum_each_column() -> None:
    rows = [
        row("Ana", expected_seconds=100, worked_seconds=90, balance_seconds=-10, late_seconds=5),
        row("Bia", expected_seconds=200, worked_seconds=230, balance_seconds=30, incomplete_days=2),
    ]

    _, totals = summarize_month(rows, MonthlySummarySort.NAME, SortDirection.ASC)

    assert totals.employee_count == 2
    assert totals.expected_seconds == 300
    assert totals.worked_seconds == 320
    assert totals.balance_seconds == 20
    assert totals.late_seconds == 5
    assert totals.incomplete_days == 2
    assert totals.overtime_seconds == 0
    assert totals.days_with_records == 0


@pytest.mark.parametrize(
    ("sort_by", "field"),
    [
        (MonthlySummarySort.EXPECTED, "expected_seconds"),
        (MonthlySummarySort.WORKED, "worked_seconds"),
        (MonthlySummarySort.BALANCE, "balance_seconds"),
        (MonthlySummarySort.OVERTIME, "overtime_seconds"),
        (MonthlySummarySort.DEFICIT, "deficit_seconds"),
        (MonthlySummarySort.LATE, "late_seconds"),
        (MonthlySummarySort.ABSENCES, "unjustified_absence_days"),
        (MonthlySummarySort.INCOMPLETE, "incomplete_days"),
    ],
)
def test_sorts_by_each_column_in_both_directions(sort_by: MonthlySummarySort, field: str) -> None:
    rows = [row("Caio", **{field: 3}), row("Ana", **{field: 1}), row("Bia", **{field: 2})]

    ascending, _ = summarize_month(rows, sort_by, SortDirection.ASC)
    descending, _ = summarize_month(rows, sort_by, SortDirection.DESC)

    assert [item.full_name for item in ascending] == ["Ana", "Bia", "Caio"]
    assert [item.full_name for item in descending] == ["Caio", "Bia", "Ana"]


def test_sorts_by_name_ignoring_case() -> None:
    rows = [row("bruno"), row("Caio"), row("ana")]

    ascending, _ = summarize_month(rows, MonthlySummarySort.NAME, SortDirection.ASC)
    descending, _ = summarize_month(rows, MonthlySummarySort.NAME, SortDirection.DESC)

    assert [item.full_name for item in ascending] == ["ana", "bruno", "Caio"]
    assert [item.full_name for item in descending] == ["Caio", "bruno", "ana"]


@pytest.mark.parametrize("direction", [SortDirection.ASC, SortDirection.DESC])
def test_ties_are_broken_by_name_ascending(direction: SortDirection) -> None:
    rows = [row("Dora", 5), row("Caio", 9), row("Bia", 5), row("Ana", 5)]

    ordered, _ = summarize_month(rows, MonthlySummarySort.BALANCE, direction)

    names = [item.full_name for item in ordered]
    tied = [name for name in names if name != "Caio"]
    assert tied == ["Ana", "Bia", "Dora"]
    assert names.index("Caio") == (3 if direction == SortDirection.ASC else 0)


def test_empty_list_has_zero_totals() -> None:
    ordered, totals = summarize_month([], MonthlySummarySort.NAME, SortDirection.ASC)

    assert ordered == []
    assert totals.employee_count == 0
    assert totals.expected_seconds == totals.worked_seconds == totals.balance_seconds == 0
    assert totals.unjustified_absence_days == totals.incomplete_days == 0
