from uuid import UUID

from punch_clock.modules.punches.application.mappers import to_punch_dto
from punch_clock.modules.timesheets.application.dtos.timesheet_day_dto import TimesheetDayDto
from punch_clock.modules.timesheets.application.dtos.timesheet_totals_dto import (
    TimesheetTotalsDto,
)
from punch_clock.modules.timesheets.application.responses.timesheet_response import (
    TimesheetResponse,
)
from punch_clock.modules.timesheets.domain.timesheet import Timesheet
from punch_clock.modules.timesheets.domain.timesheet_day import TimesheetDay


def to_timesheet_day_dto(day: TimesheetDay) -> TimesheetDayDto:
    return TimesheetDayDto(
        date=day.day,
        weekday=day.weekday,
        is_work_day=day.is_work_day,
        is_today=day.is_today,
        is_future=day.is_future,
        punches=[to_punch_dto(punch) for punch in day.punches],
        worked_seconds=int(day.worked.total_seconds()),
        lunch_seconds=int(day.lunch.total_seconds()),
        is_incomplete=day.is_incomplete,
    )


def to_timesheet_response(
    user_id: UUID, full_name: str, time_zone: str, timesheet: Timesheet
) -> TimesheetResponse:
    return TimesheetResponse(
        user_id=user_id,
        full_name=full_name,
        month=str(timesheet.period),
        time_zone=time_zone,
        days=[to_timesheet_day_dto(day) for day in timesheet.days],
        totals=TimesheetTotalsDto(
            worked_seconds=int(timesheet.worked.total_seconds()),
            days_with_records=timesheet.days_with_records,
            incomplete_days=timesheet.incomplete_days,
        ),
    )
