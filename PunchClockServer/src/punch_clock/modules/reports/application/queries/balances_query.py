from dataclasses import dataclass

from punch_clock.modules.reports.application.employee_filter import EmployeeFilter
from punch_clock.modules.reports.domain.balance_sort import BalanceSort
from punch_clock.modules.reports.domain.sort_direction import SortDirection


@dataclass(frozen=True, slots=True)
class BalancesQuery:
    filters: EmployeeFilter = EmployeeFilter()
    sort_by: BalanceSort = BalanceSort.NAME
    direction: SortDirection = SortDirection.ASC
