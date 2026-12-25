from dataclasses import dataclass, field

from punch_clock.modules.reports.application.employee_filter import EmployeeFilter
from punch_clock.modules.reports.domain.monthly_summary_sort import MonthlySummarySort
from punch_clock.modules.reports.domain.sort_direction import SortDirection
from punch_clock.shared.team_access import Actor


@dataclass(frozen=True, slots=True)
class MonthlySummaryQuery:
    month: str
    filters: EmployeeFilter = EmployeeFilter()
    sort_by: MonthlySummarySort = MonthlySummarySort.NAME
    direction: SortDirection = SortDirection.ASC
    actor: Actor = field(kw_only=True)
