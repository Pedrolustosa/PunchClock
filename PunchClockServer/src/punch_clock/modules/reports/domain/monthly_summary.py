from collections.abc import Callable, Sequence
from dataclasses import dataclass
from uuid import UUID

from punch_clock.modules.reports.domain.monthly_summary_sort import MonthlySummarySort
from punch_clock.modules.reports.domain.sort_direction import SortDirection
from punch_clock.modules.reports.domain.sorting import sort_rows


@dataclass(frozen=True, slots=True)
class MonthlySummaryRow:
    user_id: UUID
    full_name: str
    expected_seconds: int
    worked_seconds: int
    balance_seconds: int
    overtime_seconds: int
    deficit_seconds: int
    late_seconds: int
    early_leave_seconds: int
    unjustified_absence_days: int
    incomplete_days: int
    days_with_records: int


@dataclass(frozen=True, slots=True)
class MonthlySummaryTotals:
    employee_count: int
    expected_seconds: int
    worked_seconds: int
    balance_seconds: int
    overtime_seconds: int
    deficit_seconds: int
    late_seconds: int
    early_leave_seconds: int
    unjustified_absence_days: int
    incomplete_days: int
    days_with_records: int


SORT_KEYS: dict[MonthlySummarySort, Callable[[MonthlySummaryRow], object]] = {
    MonthlySummarySort.NAME: lambda row: row.full_name.casefold(),
    MonthlySummarySort.EXPECTED: lambda row: row.expected_seconds,
    MonthlySummarySort.WORKED: lambda row: row.worked_seconds,
    MonthlySummarySort.BALANCE: lambda row: row.balance_seconds,
    MonthlySummarySort.OVERTIME: lambda row: row.overtime_seconds,
    MonthlySummarySort.DEFICIT: lambda row: row.deficit_seconds,
    MonthlySummarySort.LATE: lambda row: row.late_seconds,
    MonthlySummarySort.ABSENCES: lambda row: row.unjustified_absence_days,
    MonthlySummarySort.INCOMPLETE: lambda row: row.incomplete_days,
}


def summarize_month(
    rows: Sequence[MonthlySummaryRow],
    sort_by: MonthlySummarySort,
    direction: SortDirection,
) -> tuple[list[MonthlySummaryRow], MonthlySummaryTotals]:
    totals = MonthlySummaryTotals(
        employee_count=len(rows),
        expected_seconds=sum(row.expected_seconds for row in rows),
        worked_seconds=sum(row.worked_seconds for row in rows),
        balance_seconds=sum(row.balance_seconds for row in rows),
        overtime_seconds=sum(row.overtime_seconds for row in rows),
        deficit_seconds=sum(row.deficit_seconds for row in rows),
        late_seconds=sum(row.late_seconds for row in rows),
        early_leave_seconds=sum(row.early_leave_seconds for row in rows),
        unjustified_absence_days=sum(row.unjustified_absence_days for row in rows),
        incomplete_days=sum(row.incomplete_days for row in rows),
        days_with_records=sum(row.days_with_records for row in rows),
    )
    return sort_rows(rows, SORT_KEYS[sort_by], direction), totals
