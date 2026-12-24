from punch_clock.modules.reports.application.requests.report_filters_params import (
    ReportFiltersParams,
)
from punch_clock.modules.reports.domain.balance_sort import BalanceSort
from punch_clock.modules.reports.domain.sort_direction import SortDirection


class BalancesParams(ReportFiltersParams):
    sort_by: BalanceSort = BalanceSort.NAME
    direction: SortDirection = SortDirection.ASC
