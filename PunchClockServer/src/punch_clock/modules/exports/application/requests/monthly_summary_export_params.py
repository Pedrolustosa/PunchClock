from punch_clock.modules.exports.application.requests.export_params import ExportParams
from punch_clock.modules.reports.application.requests.monthly_summary_params import (
    MonthlySummaryParams,
)


class MonthlySummaryExportParams(MonthlySummaryParams, ExportParams):
    pass
