from datetime import UTC
from zoneinfo import ZoneInfo

from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository
from punch_clock.modules.reports.application.eligibility import started_by
from punch_clock.modules.reports.application.employee_loader import load_report_employees
from punch_clock.modules.reports.application.mappers import (
    to_monthly_summary_row_dto,
    to_monthly_summary_totals_dto,
)
from punch_clock.modules.reports.application.ports.timesheet_assembler import (
    TimesheetAssembler,
)
from punch_clock.modules.reports.application.queries.monthly_summary_query import (
    MonthlySummaryQuery,
)
from punch_clock.modules.reports.application.responses.monthly_summary_response import (
    MonthlySummaryResponse,
)
from punch_clock.modules.reports.domain.exceptions import FutureReportMonthError
from punch_clock.modules.reports.domain.monthly_summary import MonthlySummaryRow, summarize_month
from punch_clock.modules.timesheets.application.month_period import MonthPeriod
from punch_clock.modules.timesheets.application.ports.closed_month_reader import (
    ClosedMonthReader,
)
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.shared.clock import Clock
from punch_clock.shared.team_access import TeamAccess


class MonthlySummaryHandler:
    def __init__(
        self,
        users: UserRepository,
        punches: PunchRepository,
        timesheets: TimesheetAssembler,
        closed_months: ClosedMonthReader,
        clock: Clock,
        time_zone: ZoneInfo,
        team: TeamAccess,
    ) -> None:
        self._team = team
        self._users = users
        self._punches = punches
        self._timesheets = timesheets
        self._closed_months = closed_months
        self._clock = clock
        self._time_zone = time_zone

    async def handle(self, query: MonthlySummaryQuery) -> MonthlySummaryResponse:
        period = MonthPeriod.parse(query.month)
        today = self._clock.now().astimezone(UTC).astimezone(self._time_zone).date()
        if period.first_day > today:
            raise FutureReportMonthError()

        employees = await load_report_employees(
            self._users, query.filters, await self._team.scope(query.actor)
        )
        first_work_dates = await self._punches.get_first_work_dates()
        eligible = started_by(employees, first_work_dates, period.last_day)

        rows: list[MonthlySummaryRow] = []
        for user in eligible:
            totals = (
                await self._timesheets.assemble_timesheet(
                    user, period, first_work_dates.get(user.id)
                )
            ).totals
            rows.append(
                MonthlySummaryRow(
                    user_id=user.id,
                    full_name=user.full_name,
                    expected_seconds=totals.expected_seconds,
                    worked_seconds=totals.worked_seconds,
                    balance_seconds=totals.balance_seconds,
                    overtime_seconds=totals.overtime_seconds,
                    deficit_seconds=totals.deficit_seconds,
                    late_seconds=totals.late_seconds,
                    early_leave_seconds=totals.early_leave_seconds,
                    unjustified_absence_days=totals.unjustified_absence_days,
                    incomplete_days=totals.incomplete_days,
                    days_with_records=totals.days_with_records,
                )
            )

        ordered, summary = summarize_month(rows, query.sort_by, query.direction)
        by_id = {user.id: user for user in eligible}
        return MonthlySummaryResponse(
            month=str(period),
            is_closed=await self._closed_months.get_closure(str(period)) is not None,
            items=[to_monthly_summary_row_dto(row, by_id) for row in ordered],
            totals=to_monthly_summary_totals_dto(summary),
        )
