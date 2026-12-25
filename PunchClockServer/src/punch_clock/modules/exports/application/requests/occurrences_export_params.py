from datetime import date

from pydantic import Field

from punch_clock.modules.exports.application.requests.export_params import ExportParams
from punch_clock.modules.reports.application.requests.report_filters_params import (
    ReportFiltersParams,
)
from punch_clock.modules.reports.domain.occurrences import OccurrenceType


class OccurrencesExportParams(ReportFiltersParams, ExportParams):
    date_from: date
    date_to: date
    types: list[OccurrenceType] = Field(default_factory=list)
