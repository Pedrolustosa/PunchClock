from punch_clock.modules.exports.application.requests.export_params import ExportParams
from punch_clock.modules.timesheets.application.requests.timesheet_query_params import (
    TimesheetQueryParams,
)


class TimesheetExportParams(TimesheetQueryParams, ExportParams):
    pass
