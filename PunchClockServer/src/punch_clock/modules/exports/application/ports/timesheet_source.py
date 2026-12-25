from typing import Protocol
from uuid import UUID

from punch_clock.modules.timesheets.application.timesheet_view import TimesheetView


class TimesheetSource(Protocol):
    async def build_view(self, user_id: UUID, month: str | None) -> TimesheetView: ...
