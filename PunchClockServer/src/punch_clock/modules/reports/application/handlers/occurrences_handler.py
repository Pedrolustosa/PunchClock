from collections import Counter
from datetime import UTC, date, timedelta
from math import ceil
from zoneinfo import ZoneInfo

from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository
from punch_clock.modules.reports.application.collected_occurrences import CollectedOccurrences
from punch_clock.modules.reports.application.eligibility import started_by
from punch_clock.modules.reports.application.employee_loader import load_report_employees
from punch_clock.modules.reports.application.ports.timesheet_assembler import (
    TimesheetAssembler,
)
from punch_clock.modules.reports.application.queries.occurrences_query import (
    OccurrencesQuery,
)
from punch_clock.modules.reports.application.responses.occurrences_response import (
    OccurrencesResponse,
)
from punch_clock.modules.reports.domain.employee_day import EmployeeDay
from punch_clock.modules.reports.domain.exceptions import InvalidReportPeriodError
from punch_clock.modules.reports.domain.occurrences import OccurrenceType, extract_occurrences
from punch_clock.modules.timesheets.application.month_period import MonthPeriod
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.shared.clock import Clock
from punch_clock.shared.team_access import TeamAccess

MAX_PERIOD_DAYS = 93


def months_between(date_from: date, date_to: date) -> list[MonthPeriod]:
    months: list[MonthPeriod] = []
    current = MonthPeriod.containing(date_from)
    while current.first_day <= date_to:
        months.append(current)
        current = MonthPeriod.containing(current.last_day + timedelta(days=1))
    return months


def check_period(date_from: date, date_to: date, today: date) -> None:
    if date_from > date_to:
        raise InvalidReportPeriodError("'dateFrom' cannot be after 'dateTo'.", field="dateFrom")
    if (date_to - date_from).days + 1 > MAX_PERIOD_DAYS:
        raise InvalidReportPeriodError(f"The period cannot exceed {MAX_PERIOD_DAYS} days.")
    if date_to > today:
        raise InvalidReportPeriodError("'dateTo' cannot be in the future.")


class OccurrencesHandler:
    def __init__(
        self,
        users: UserRepository,
        punches: PunchRepository,
        timesheets: TimesheetAssembler,
        clock: Clock,
        time_zone: ZoneInfo,
        team: TeamAccess,
    ) -> None:
        self._team = team
        self._users = users
        self._punches = punches
        self._timesheets = timesheets
        self._clock = clock
        self._time_zone = time_zone

    async def handle(self, query: OccurrencesQuery) -> OccurrencesResponse:
        collected = await self.collect(query)
        start = (query.page - 1) * query.page_size
        return OccurrencesResponse(
            date_from=query.date_from,
            date_to=query.date_to,
            items=collected.items(start, start + query.page_size),
            page=query.page,
            page_size=query.page_size,
            total_items=collected.total,
            total_pages=ceil(collected.total / query.page_size),
            summary=collected.summary,
        )

    async def collect(self, query: OccurrencesQuery) -> CollectedOccurrences:
        today = self._clock.now().astimezone(UTC).astimezone(self._time_zone).date()
        check_period(query.date_from, query.date_to, today)

        employees = await load_report_employees(
            self._users, query.filters, await self._team.scope(query.actor)
        )
        first_work_dates = await self._punches.get_first_work_dates()
        eligible = started_by(employees, first_work_dates, query.date_to)

        days: list[EmployeeDay] = []
        for user in eligible:
            first_work_date = first_work_dates[user.id]
            for period in months_between(query.date_from, query.date_to):
                if period.last_day < first_work_date:
                    continue
                timesheet = await self._timesheets.assemble_timesheet(user, period, first_work_date)
                days.extend(
                    EmployeeDay(
                        day=day.date,
                        weekday=day.weekday.value,
                        user_id=user.id,
                        full_name=user.full_name,
                        expected_seconds=day.expected_seconds,
                        late_seconds=day.late_seconds,
                        early_leave_seconds=day.early_leave_seconds,
                        is_unjustified_absence=day.is_unjustified_absence,
                        is_incomplete=day.is_incomplete,
                    )
                    for day in timesheet.days
                )

        wanted = set(query.types) or set(OccurrenceType)
        occurrences = [
            occurrence
            for occurrence in extract_occurrences(days, query.date_from, query.date_to)
            if occurrence.type in wanted
        ]
        counts = Counter(occurrence.type for occurrence in occurrences)
        return CollectedOccurrences(
            occurrences=occurrences,
            employees={user.id: user for user in eligible},
            summary={kind: counts.get(kind, 0) for kind in OccurrenceType},
        )
