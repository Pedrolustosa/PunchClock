from collections import Counter
from collections.abc import Collection, Iterable, Sequence
from datetime import date, timedelta

from punch_clock.modules.reports.domain.employee_day import EmployeeDay
from punch_clock.modules.reports.domain.monthly_summary import (
    MonthlySummaryRow,
    MonthlySummaryTotals,
    summarize_month,
)
from punch_clock.modules.reports.domain.monthly_summary_sort import MonthlySummarySort
from punch_clock.modules.reports.domain.occurrences import (
    Occurrence,
    OccurrenceType,
    extract_occurrences,
)
from punch_clock.modules.reports.domain.sort_direction import SortDirection
from punch_clock.modules.timesheets.application.dtos.timesheet_day_dto import TimesheetDayDto
from punch_clock.modules.timesheets.application.dtos.timesheet_totals_dto import (
    TimesheetTotalsDto,
)
from punch_clock.modules.timesheets.application.month_period import MonthPeriod
from punch_clock.modules.users.domain.user import User


def months_between(date_from: date, date_to: date) -> list[MonthPeriod]:
    months: list[MonthPeriod] = []
    current = MonthPeriod.containing(date_from)
    while current.first_day <= date_to:
        months.append(current)
        current = MonthPeriod.containing(current.last_day + timedelta(days=1))
    return months


def to_monthly_summary_row(user: User, totals: TimesheetTotalsDto) -> MonthlySummaryRow:
    return MonthlySummaryRow(
        user_id=user.id,
        full_name=user.full_name,
        expected_seconds=totals.expected_seconds,
        worked_seconds=totals.worked_seconds,
        balance_seconds=totals.balance_seconds,
        overtime_seconds=totals.overtime_seconds,
        deficit_seconds=totals.deficit_seconds,
        late_seconds=totals.late_seconds,
        early_leave_seconds=totals.early_leave_seconds,
        unjustified_absence_days=totals.unjustified_absence_days,
        incomplete_days=totals.incomplete_days,
        days_with_records=totals.days_with_records,
    )


def monthly_totals(rows: Sequence[MonthlySummaryRow]) -> MonthlySummaryTotals:
    return summarize_month(rows, MonthlySummarySort.NAME, SortDirection.ASC)[1]


def to_employee_days(user: User, days: Iterable[TimesheetDayDto]) -> list[EmployeeDay]:
    return [
        EmployeeDay(
            day=day.date,
            weekday=day.weekday.value,
            user_id=user.id,
            full_name=user.full_name,
            expected_seconds=day.expected_seconds,
            late_seconds=day.late_seconds,
            early_leave_seconds=day.early_leave_seconds,
            is_unjustified_absence=day.is_unjustified_absence,
            is_incomplete=day.is_incomplete,
        )
        for day in days
    ]


def summarize_occurrences(
    days: Iterable[EmployeeDay],
    date_from: date,
    date_to: date,
    types: Collection[OccurrenceType] = (),
) -> tuple[list[Occurrence], dict[OccurrenceType, int]]:
    wanted = set(types) or set(OccurrenceType)
    occurrences = [
        occurrence
        for occurrence in extract_occurrences(days, date_from, date_to)
        if occurrence.type in wanted
    ]
    counts = Counter(occurrence.type for occurrence in occurrences)
    return occurrences, {kind: counts.get(kind, 0) for kind in OccurrenceType}


__all__ = [
    "EmployeeDay",
    "MonthlySummaryRow",
    "MonthlySummaryTotals",
    "OccurrenceType",
    "monthly_totals",
    "months_between",
    "summarize_occurrences",
    "to_employee_days",
    "to_monthly_summary_row",
]
