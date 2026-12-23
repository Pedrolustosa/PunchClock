from collections import defaultdict
from datetime import UTC, date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from punch_clock.modules.punches.application.day_summary import Punch
from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository
from punch_clock.modules.schedules.application.ports.schedule_repository import (
    ScheduleRepository,
)
from punch_clock.modules.schedules.application.work_schedule import default_schedule
from punch_clock.modules.timesheets.application.dtos.timesheet_totals_dto import (
    TimesheetTotalsDto,
)
from punch_clock.modules.timesheets.application.mappers import (
    to_timesheet_response,
    to_timesheet_totals_dto,
    to_workday_rules,
)
from punch_clock.modules.timesheets.application.responses.timesheet_response import (
    TimesheetResponse,
)
from punch_clock.modules.timesheets.domain.build_timesheet import build_timesheet
from punch_clock.modules.timesheets.domain.exceptions import FutureMonthError
from punch_clock.modules.timesheets.domain.month_period import MonthPeriod
from punch_clock.modules.timesheets.domain.timesheet import Timesheet
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import UserNotFoundError
from punch_clock.modules.users.domain.user import User
from punch_clock.shared.clock import Clock


class TimesheetService:
    def __init__(
        self,
        users: UserRepository,
        schedules: ScheduleRepository,
        punches: PunchRepository,
        clock: Clock,
        time_zone: ZoneInfo,
    ) -> None:
        self._users = users
        self._schedules = schedules
        self._punches = punches
        self._clock = clock
        self._time_zone = time_zone

    async def build(self, user_id: UUID, month: str | None) -> TimesheetResponse:
        now = self._clock.now().astimezone(UTC)
        today = now.astimezone(self._time_zone).date()
        period = MonthPeriod.parse(month) if month else MonthPeriod.containing(today)
        if period.first_day > today:
            raise FutureMonthError()

        user = await self._load_user(user_id)
        timesheet = await self._calculate(user, period, today, now)
        return to_timesheet_response(user.id, user.full_name, self._time_zone.key, timesheet)

    async def month_totals(self, user_id: UUID, period: MonthPeriod) -> TimesheetTotalsDto:
        now = self._clock.now().astimezone(UTC)
        today = now.astimezone(self._time_zone).date()
        user = await self._load_user(user_id)
        timesheet = await self._calculate(user, period, today, now)
        return to_timesheet_totals_dto(timesheet)

    async def _load_user(self, user_id: UUID) -> User:
        user = await self._users.get_by_id(user_id)
        if user is None:
            raise UserNotFoundError()
        return user

    async def _calculate(
        self, user: User, period: MonthPeriod, today: date, now: datetime
    ) -> Timesheet:
        schedule = await self._schedules.get_by_user_id(user.id) or default_schedule(user.id)
        punches = await self._punches.list_by_user_and_period(
            user.id, period.first_day, period.last_day
        )
        punches_by_date: defaultdict[date, list[Punch]] = defaultdict(list)
        for punch in punches:
            punches_by_date[punch.work_date].append(punch)

        return build_timesheet(
            period,
            today,
            now,
            to_workday_rules(schedule),
            punches_by_date,
            self._time_zone.key,
        )
