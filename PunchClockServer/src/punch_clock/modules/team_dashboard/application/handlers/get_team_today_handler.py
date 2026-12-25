from collections import defaultdict
from datetime import UTC
from uuid import UUID
from zoneinfo import ZoneInfo

from punch_clock.modules.absences.application.absence_marks import AbsenceCoverageSource
from punch_clock.modules.holidays.application.holiday_marks import HolidayMarkSource
from punch_clock.modules.punches.application.day_summary import Punch, summarize_day
from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository
from punch_clock.modules.reports.application.employee_filter import EmployeeFilter
from punch_clock.modules.reports.application.employee_loader import load_report_employees
from punch_clock.modules.schedules.application.ports.schedule_repository import (
    ScheduleRepository,
)
from punch_clock.modules.schedules.application.work_schedule import default_schedule
from punch_clock.modules.team_dashboard.application.mappers import (
    to_today_counts_dto,
    to_today_employee_dto,
)
from punch_clock.modules.team_dashboard.application.queries.get_team_today_query import (
    GetTeamTodayQuery,
)
from punch_clock.modules.team_dashboard.application.responses.team_today_response import (
    TeamTodayResponse,
)
from punch_clock.modules.team_dashboard.domain.classify_today import classify_today
from punch_clock.modules.team_dashboard.domain.today_employee import TodayEmployee
from punch_clock.modules.team_dashboard.domain.today_rules import TodayRules
from punch_clock.modules.team_dashboard.domain.today_snapshot import build_today_snapshot
from punch_clock.modules.team_dashboard.domain.today_status import WITHOUT_EXPECTED_START
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.employee_status import EmployeeStatus
from punch_clock.shared.clock import Clock
from punch_clock.shared.team_access import TeamAccess


class GetTeamTodayHandler:
    def __init__(
        self,
        users: UserRepository,
        punches: PunchRepository,
        schedules: ScheduleRepository,
        absences: AbsenceCoverageSource,
        holidays: HolidayMarkSource,
        clock: Clock,
        time_zone: ZoneInfo,
        team: TeamAccess,
    ) -> None:
        self._users = users
        self._punches = punches
        self._schedules = schedules
        self._absences = absences
        self._holidays = holidays
        self._clock = clock
        self._time_zone = time_zone
        self._team = team

    async def handle(self, query: GetTeamTodayQuery) -> TeamTodayResponse:
        now = self._clock.now().astimezone(UTC)
        now_local = now.astimezone(self._time_zone)
        today = now_local.date()

        employees = await load_report_employees(
            self._users,
            EmployeeFilter(status=EmployeeStatus.ACTIVE, department=query.department),
            await self._team.scope(query.actor),
        )
        user_ids = [user.id for user in employees]

        punches_by_user: defaultdict[UUID, list[Punch]] = defaultdict(list)
        for punch in await self._punches.list_by_date_for_users(today, user_ids):
            punches_by_user[punch.user_id].append(punch)
        schedules = {
            schedule.user_id: schedule
            for schedule in await self._schedules.list_by_user_ids(user_ids)
        }
        absences = {
            absence.user_id: absence
            for absence in await self._absences.list_covering_date(today, user_ids)
        }
        is_holiday = bool(await self._holidays.list_between(today, today))

        rows: list[TodayEmployee] = []
        for user in employees:
            schedule = schedules.get(user.id) or default_schedule(user.id)
            punches = sorted(punches_by_user[user.id], key=lambda punch: punch.punched_at)
            summary = summarize_day(punches, now)
            absence = absences.get(user.id)
            status = classify_today(
                now_local,
                TodayRules(
                    is_work_day=schedule.is_work_day(today),
                    start_time=schedule.start_time,
                    end_time=schedule.end_time,
                    tolerance_minutes=schedule.tolerance_minutes,
                ),
                summary,
                is_holiday,
                absence.kind.value if absence else None,
            )
            rows.append(
                TodayEmployee(
                    user_id=user.id,
                    full_name=user.full_name,
                    email=user.email,
                    department=user.department,
                    status=status,
                    absence_kind=absence.kind.value if absence else None,
                    first_entry_at=summary.first_entry_at,
                    last_punch_at=summary.last_punch_at,
                    worked_seconds=int(summary.worked.total_seconds()),
                    expected_start=(
                        None if status in WITHOUT_EXPECTED_START else schedule.start_time
                    ),
                )
            )

        ordered, counts = build_today_snapshot(rows)
        return TeamTodayResponse(
            date=today,
            server_time=now,
            counts=to_today_counts_dto(counts),
            items=[to_today_employee_dto(row) for row in ordered],
        )
