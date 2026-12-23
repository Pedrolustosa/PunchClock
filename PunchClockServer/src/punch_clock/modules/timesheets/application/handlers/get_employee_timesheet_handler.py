from punch_clock.modules.timesheets.application.queries.get_employee_timesheet_query import (
    GetEmployeeTimesheetQuery,
)
from punch_clock.modules.timesheets.application.responses.timesheet_response import (
    TimesheetResponse,
)
from punch_clock.modules.timesheets.application.timesheet_service import TimesheetService


class GetEmployeeTimesheetHandler:
    def __init__(self, timesheets: TimesheetService) -> None:
        self._timesheets = timesheets

    async def handle(self, query: GetEmployeeTimesheetQuery) -> TimesheetResponse:
        return await self._timesheets.build(query.user_id, query.month)
