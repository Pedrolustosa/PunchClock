from pydantic import Field

from punch_clock.modules.reports.application.requests.report_filters_params import (
    ReportFiltersParams,
)
from punch_clock.modules.reports.domain.monthly_summary_sort import MonthlySummarySort
from punch_clock.modules.reports.domain.sort_direction import SortDirection

MONTH_PATTERN = r"^[0-9]{4}-(0[1-9]|1[0-2])$"


class MonthlySummaryParams(ReportFiltersParams):
    month: str = Field(pattern=MONTH_PATTERN)
    sort_by: MonthlySummarySort = MonthlySummarySort.NAME
    direction: SortDirection = SortDirection.ASC
