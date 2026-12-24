from dataclasses import dataclass

from punch_clock.modules.reports.application.employee_filter import EmployeeFilter
from punch_clock.modules.reports.domain.monthly_summary_sort import MonthlySummarySort
from punch_clock.modules.reports.domain.sort_direction import SortDirection


@dataclass(frozen=True, slots=True)
class MonthlySummaryQuery:
    month: str
    filters: EmployeeFilter = EmployeeFilter()
    sort_by: MonthlySummarySort = MonthlySummarySort.NAME
    direction: SortDirection = SortDirection.ASC
