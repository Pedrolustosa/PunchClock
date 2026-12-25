from collections import defaultdict
from datetime import UTC, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from punch_clock.modules.adjustments.application.pending_counter import count_pending_in_scope
from punch_clock.modules.adjustments.application.ports.adjustment_repository import (
    AdjustmentRepository,
)
from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository
from punch_clock.modules.reports.application.eligibility import started_by
from punch_clock.modules.reports.application.employee_filter import EmployeeFilter
from punch_clock.modules.reports.application.employee_loader import load_report_employees
from punch_clock.modules.reports.application.ports.timesheet_assembler import (
    TimesheetAssembler,
)
from punch_clock.modules.reports.application.report_calculations import (
    EmployeeDay,
    MonthlySummaryRow,
    OccurrenceType,
    monthly_totals,
    months_between,
    summarize_occurrences,
    to_employee_days,
    to_monthly_summary_row,
)
from punch_clock.modules.team_dashboard.application.dtos.month_to_date_dto import MonthToDateDto
from punch_clock.modules.team_dashboard.application.mappers import (
    to_attendance_day,
    to_occurrence_counts_dto,
    to_trend_day_dto,
)
from punch_clock.modules.team_dashboard.application.queries.get_team_summary_query import (
    GetTeamSummaryQuery,
)
from punch_clock.modules.team_dashboard.application.responses.team_summary_response import (
    TeamSummaryResponse,
)
from punch_clock.modules.team_dashboard.domain.attendance_day import AttendanceDay
from punch_clock.modules.team_dashboard.domain.trend import build_trend
from punch_clock.modules.timesheets.application.month_period import MonthPeriod
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.shared.clock import Clock
from punch_clock.shared.team_access import TeamAccess

TREND_DAYS = 14
RECENT_DAYS = 7


class GetTeamSummaryHandler:
    def __init__(
        self,
        users: UserRepository,
        punches: PunchRepository,
        timesheets: TimesheetAssembler,
        adjustments: AdjustmentRepository,
        clock: Clock,
        time_zone: ZoneInfo,
        team: TeamAccess,
    ) -> None:
        self._users = users
        self._punches = punches
        self._timesheets = timesheets
        self._adjustments = adjustments
        self._clock = clock
        self._time_zone = time_zone
        self._team = team

    async def handle(self, query: GetTeamSummaryQuery) -> TeamSummaryResponse:
        today = self._clock.now().astimezone(UTC).astimezone(self._time_zone).date()
        period = MonthPeriod.containing(today)
        yesterday = today - timedelta(days=1)
        trend_start = today - timedelta(days=TREND_DAYS)
        recent_start = today - timedelta(days=RECENT_DAYS)

        scope = await self._team.scope(query.actor)
        employees = await load_report_employees(
            self._users, EmployeeFilter(department=query.department), scope
        )
        pending = await count_pending_in_scope(self._adjustments, scope)
        first_work_dates = await self._punches.get_first_work_dates()
        eligible = started_by(employees, first_work_dates, period.last_day)
        months = months_between(min(trend_start, period.first_day), today)

        rows: list[MonthlySummaryRow] = []
        days: list[EmployeeDay] = []
        attendance: defaultdict[UUID, list[AttendanceDay]] = defaultdict(list)
        for user in eligible:
            first_work_date = first_work_dates[user.id]
            for month in months:
                if month.last_day < first_work_date:
                    continue
                timesheet = await self._timesheets.assemble_timesheet(user, month, first_work_date)
                if month == period:
                    rows.append(to_monthly_summary_row(user, timesheet.totals))
                days.extend(to_employee_days(user, timesheet.days))
                attendance[user.id].extend(to_attendance_day(day) for day in timesheet.days)

        totals = monthly_totals(rows)
        _, month_counts = summarize_occurrences(days, period.first_day, today)
        _, recent_counts = summarize_occurrences(
            days, recent_start, yesterday, (OccurrenceType.INCOMPLETE_DAY,)
        )
        trend = build_trend(
            attendance,
            {user.id: first_work_dates[user.id] for user in eligible},
            trend_start,
            yesterday,
        )
        return TeamSummaryResponse(
            month=str(period),
            month_to_date=MonthToDateDto(
                expected_seconds=totals.expected_seconds,
                worked_seconds=totals.worked_seconds,
                balance_seconds=totals.balance_seconds,
                occurrences=to_occurrence_counts_dto(month_counts),
            ),
            pending_adjustments=pending,
            incomplete_days_last7=recent_counts[OccurrenceType.INCOMPLETE_DAY],
            trend=[to_trend_day_dto(day) for day in trend],
        )
