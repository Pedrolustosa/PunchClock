from punch_clock.modules.timesheets.application.queries.get_my_timesheet_query import (
    GetMyTimesheetQuery,
)
from punch_clock.modules.timesheets.application.responses.timesheet_response import (
    TimesheetResponse,
)
from punch_clock.modules.timesheets.application.timesheet_service import TimesheetService


class GetMyTimesheetHandler:
    def __init__(self, timesheets: TimesheetService) -> None:
        self._timesheets = timesheets

    async def handle(self, query: GetMyTimesheetQuery) -> TimesheetResponse:
        return await self._timesheets.build(query.user_id, query.month)
