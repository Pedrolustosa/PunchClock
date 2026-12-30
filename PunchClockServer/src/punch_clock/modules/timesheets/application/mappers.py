from collections.abc import Mapping
from uuid import UUID

from punch_clock.modules.punches.application.mappers import to_punch_dto
from punch_clock.modules.schedules.application.work_schedule import Weekday, WorkSchedule
from punch_clock.modules.timesheets.application.dtos.day_absence_dto import DayAbsenceDto
from punch_clock.modules.timesheets.application.dtos.day_holiday_dto import DayHolidayDto
from punch_clock.modules.timesheets.application.dtos.timesheet_closure_dto import (
    TimesheetClosureDto,
)
from punch_clock.modules.timesheets.application.dtos.timesheet_day_dto import TimesheetDayDto
from punch_clock.modules.timesheets.application.dtos.timesheet_totals_dto import (
    TimesheetTotalsDto,
)
from punch_clock.modules.timesheets.application.responses.timesheet_response import (
    TimesheetResponse,
)
from punch_clock.modules.timesheets.domain.timesheet import Timesheet
from punch_clock.modules.timesheets.domain.timesheet_day import TimesheetDay
from punch_clock.modules.timesheets.domain.workday_rules import WorkdayRules
from punch_clock.shared.geolocation import LocationSummary


def to_workday_rules(schedule: WorkSchedule) -> dict[Weekday, WorkdayRules]:
    return {
        weekday: WorkdayRules(
            is_work_day=weekday in schedule.work_days,
            start_time=schedule.start_time,
            end_time=schedule.end_time,
            expected_seconds=schedule.daily_minutes * 60,
            tolerance_seconds=schedule.tolerance_minutes * 60,
        )
        for weekday in Weekday
    }


def to_timesheet_day_dto(
    day: TimesheetDay, locations: Mapping[UUID, LocationSummary] | None = None
) -> TimesheetDayDto:
    summaries = locations or {}
    return TimesheetDayDto(
        date=day.day,
        weekday=day.weekday,
        is_work_day=day.is_work_day,
        is_today=day.is_today,
        is_future=day.is_future,
        punches=[to_punch_dto(punch, summaries.get(punch.id)) for punch in day.punches],
        worked_seconds=int(day.worked.total_seconds()),
        lunch_seconds=int(day.lunch.total_seconds()),
        is_incomplete=day.is_incomplete,
        expected_seconds=day.calculation.expected_seconds,
        balance_seconds=day.calculation.balance_seconds,
        late_seconds=day.calculation.late_seconds,
        early_leave_seconds=day.calculation.early_leave_seconds,
        counts_for_balance=day.calculation.counts_for_balance,
        absence=DayAbsenceDto(id=day.absence.id, kind=day.absence.kind) if day.absence else None,
        is_unjustified_absence=day.calculation.is_unjustified_absence,
        holiday=(
            DayHolidayDto(id=day.holiday.id, name=day.holiday.name, kind=day.holiday.kind)
            if day.holiday
            else None
        ),
    )


def to_timesheet_totals_dto(timesheet: Timesheet) -> TimesheetTotalsDto:
    return TimesheetTotalsDto(
        worked_seconds=int(timesheet.worked.total_seconds()),
        days_with_records=timesheet.days_with_records,
        incomplete_days=timesheet.incomplete_days,
        expected_seconds=timesheet.balance.expected_seconds,
        balance_seconds=timesheet.balance.balance_seconds,
        overtime_seconds=timesheet.balance.overtime_seconds,
        deficit_seconds=timesheet.balance.deficit_seconds,
        late_seconds=timesheet.balance.late_seconds,
        early_leave_seconds=timesheet.balance.early_leave_seconds,
        counted_days=timesheet.balance.counted_days,
        absence_days=timesheet.absence_days,
        unjustified_absence_days=timesheet.unjustified_absence_days,
        holiday_days=timesheet.holiday_days,
    )


def to_timesheet_response(
    user_id: UUID,
    full_name: str,
    time_zone: str,
    timesheet: Timesheet,
    closure: TimesheetClosureDto | None = None,
    locations: Mapping[UUID, LocationSummary] | None = None,
) -> TimesheetResponse:
    return TimesheetResponse(
        user_id=user_id,
        full_name=full_name,
        month=str(timesheet.period),
        time_zone=time_zone,
        days=[to_timesheet_day_dto(day, locations) for day in timesheet.days],
        totals=to_timesheet_totals_dto(timesheet),
        closure=closure,
    )
