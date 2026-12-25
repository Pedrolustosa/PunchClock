from collections.abc import Mapping

from punch_clock.modules.reports.application.report_calculations import OccurrenceType
from punch_clock.modules.team_dashboard.application.dtos.occurrence_counts_dto import (
    OccurrenceCountsDto,
)
from punch_clock.modules.team_dashboard.application.dtos.today_counts_dto import TodayCountsDto
from punch_clock.modules.team_dashboard.application.dtos.today_employee_dto import TodayEmployeeDto
from punch_clock.modules.team_dashboard.application.dtos.trend_day_dto import TrendDayDto
from punch_clock.modules.team_dashboard.domain.attendance_day import AttendanceDay
from punch_clock.modules.team_dashboard.domain.today_counts import TodayCounts
from punch_clock.modules.team_dashboard.domain.today_employee import TodayEmployee
from punch_clock.modules.team_dashboard.domain.trend_day import TrendDay
from punch_clock.modules.timesheets.application.dtos.timesheet_day_dto import TimesheetDayDto


def to_today_employee_dto(row: TodayEmployee) -> TodayEmployeeDto:
    return TodayEmployeeDto(
        user_id=row.user_id,
        full_name=row.full_name,
        email=row.email,
        department=row.department,
        status=row.status,
        absence_kind=row.absence_kind,
        first_entry_at=row.first_entry_at,
        last_punch_at=row.last_punch_at,
        worked_seconds=row.worked_seconds,
        expected_start=row.expected_start.strftime("%H:%M") if row.expected_start else None,
    )


def to_today_counts_dto(counts: TodayCounts) -> TodayCountsDto:
    return TodayCountsDto(
        working=counts.working,
        on_lunch=counts.on_lunch,
        finished=counts.finished,
        late=counts.late,
        no_show=counts.no_show,
        not_started=counts.not_started,
        absent=counts.absent,
        holiday=counts.holiday,
        day_off=counts.day_off,
        total=counts.total,
        expected_today=counts.expected_today,
    )


def to_occurrence_counts_dto(summary: Mapping[OccurrenceType, int]) -> OccurrenceCountsDto:
    return OccurrenceCountsDto(
        unjustified_absence=summary.get(OccurrenceType.UNJUSTIFIED_ABSENCE, 0),
        late=summary.get(OccurrenceType.LATE, 0),
        early_leave=summary.get(OccurrenceType.EARLY_LEAVE, 0),
        incomplete_day=summary.get(OccurrenceType.INCOMPLETE_DAY, 0),
    )


def to_attendance_day(day: TimesheetDayDto) -> AttendanceDay:
    return AttendanceDay(
        day=day.date,
        weekday=day.weekday.value,
        is_work_day=day.is_work_day,
        is_excused=day.holiday is not None or day.absence is not None,
        has_punches=bool(day.punches),
        is_unjustified_absence=day.is_unjustified_absence,
    )


def to_trend_day_dto(day: TrendDay) -> TrendDayDto:
    return TrendDayDto(
        date=day.day,
        weekday=day.weekday,
        present=day.present,
        absent=day.absent,
        excused=day.excused,
    )
