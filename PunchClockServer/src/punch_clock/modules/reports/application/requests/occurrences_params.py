from datetime import date

from pydantic import Field

from punch_clock.modules.reports.application.requests.report_filters_params import (
    ReportFiltersParams,
)
from punch_clock.modules.reports.domain.occurrences import OccurrenceType


class OccurrencesParams(ReportFiltersParams):
    date_from: date
    date_to: date
    types: list[OccurrenceType] = Field(default_factory=list)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
