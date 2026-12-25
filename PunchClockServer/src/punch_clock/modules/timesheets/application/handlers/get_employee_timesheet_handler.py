from punch_clock.modules.timesheets.application.queries.get_employee_timesheet_query import (
    GetEmployeeTimesheetQuery,
)
from punch_clock.modules.timesheets.application.responses.timesheet_response import (
    TimesheetResponse,
)
from punch_clock.modules.timesheets.application.timesheet_service import TimesheetService
from punch_clock.shared.team_access import TeamAccess


class GetEmployeeTimesheetHandler:
    def __init__(self, timesheets: TimesheetService, team: TeamAccess) -> None:
        self._timesheets = timesheets
        self._team = team

    async def handle(self, query: GetEmployeeTimesheetQuery) -> TimesheetResponse:
        await self._team.ensure_can_access(query.actor, query.user_id)
        return await self._timesheets.build(query.user_id, query.month)
