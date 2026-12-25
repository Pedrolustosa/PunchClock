from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from punch_clock.modules.absences.application.absence_marks import (
    AbsenceKind,
    AbsenceMarkSource,
)
from punch_clock.modules.absences.application.absence_marks import (
    AbsenceMark as AbsenceRecord,
)
from punch_clock.modules.holidays.application.holiday_marks import (
    HolidayMark as HolidayRecord,
)
from punch_clock.modules.holidays.application.holiday_marks import HolidayMarkSource
from punch_clock.modules.punches.application.day_summary import Punch
from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository
from punch_clock.modules.schedules.application.ports.schedule_repository import (
    ScheduleRepository,
)
from punch_clock.modules.schedules.application.work_schedule import (
    WorkSchedule,
    default_schedule,
)
from punch_clock.modules.timesheets.application.assembled_timesheet import AssembledTimesheet
from punch_clock.modules.timesheets.application.dtos.timesheet_closure_dto import (
    TimesheetClosureDto,
)
from punch_clock.modules.timesheets.application.dtos.timesheet_totals_dto import (
    TimesheetTotalsDto,
)
from punch_clock.modules.timesheets.application.mappers import (
    to_timesheet_day_dto,
    to_timesheet_response,
    to_timesheet_totals_dto,
    to_workday_rules,
)
from punch_clock.modules.timesheets.application.month_summary import MonthSummary
from punch_clock.modules.timesheets.application.ports.closed_month_reader import (
    ClosedMonthReader,
    ScheduleSnapshot,
)
from punch_clock.modules.timesheets.application.responses.timesheet_response import (
    TimesheetResponse,
)
from punch_clock.modules.timesheets.application.timesheet_view import TimesheetView
from punch_clock.modules.timesheets.domain.absence_mark import AbsenceMark
from punch_clock.modules.timesheets.domain.build_timesheet import build_timesheet
from punch_clock.modules.timesheets.domain.day_coverage import DayCoverage
from punch_clock.modules.timesheets.domain.exceptions import FutureMonthError
from punch_clock.modules.timesheets.domain.holiday_mark import HolidayMark
from punch_clock.modules.timesheets.domain.month_period import MonthPeriod
from punch_clock.modules.timesheets.domain.timesheet import Timesheet
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import UserNotFoundError
from punch_clock.modules.users.domain.user import User
from punch_clock.shared.clock import Clock

COVERAGE_BY_KIND: dict[AbsenceKind, DayCoverage] = {
    AbsenceKind.VACATION: DayCoverage.EXCUSED,
    AbsenceKind.MEDICAL_CERTIFICATE: DayCoverage.EXCUSED,
    AbsenceKind.JUSTIFIED_ABSENCE: DayCoverage.EXCUSED,
    AbsenceKind.COMPENSATION: DayCoverage.COMPENSATION,
}


def to_absences_by_date(
    period: MonthPeriod, absences: Sequence[AbsenceRecord]
) -> dict[date, AbsenceMark]:
    by_date: dict[date, AbsenceMark] = {}
    for absence in absences:
        mark = AbsenceMark(
            id=absence.id, kind=absence.kind.value, coverage=COVERAGE_BY_KIND[absence.kind]
        )
        day = max(absence.start_date, period.first_day)
        last = min(absence.end_date, period.last_day)
        while day <= last:
            by_date[day] = mark
            day += timedelta(days=1)
    return by_date


def to_holidays_by_date(holidays: Sequence[HolidayRecord]) -> dict[date, HolidayMark]:
    return {
        holiday.date: HolidayMark(id=holiday.id, name=holiday.name, kind=holiday.kind.value)
        for holiday in holidays
    }


def to_work_schedule(user_id: UUID, snapshot: ScheduleSnapshot) -> WorkSchedule:
    return WorkSchedule(
        user_id=user_id,
        start_time=snapshot.start_time,
        end_time=snapshot.end_time,
        lunch_minutes=snapshot.lunch_minutes,
        tolerance_minutes=snapshot.tolerance_minutes,
        work_days=snapshot.work_days,
    )


class TimesheetService:
    def __init__(
        self,
        users: UserRepository,
        schedules: ScheduleRepository,
        punches: PunchRepository,
        clock: Clock,
        time_zone: ZoneInfo,
        absences: AbsenceMarkSource | None = None,
        holidays: HolidayMarkSource | None = None,
        closed_months: ClosedMonthReader | None = None,
    ) -> None:
        self._users = users
        self._schedules = schedules
        self._punches = punches
        self._clock = clock
        self._time_zone = time_zone
        self._absences = absences
        self._holidays = holidays
        self._closed_months = closed_months
        self._first_work_dates: dict[UUID, date | None] = {}

    async def build(self, user_id: UUID, month: str | None) -> TimesheetResponse:
        return (await self.build_view(user_id, month)).timesheet

    async def build_view(self, user_id: UUID, month: str | None) -> TimesheetView:
        now = self._clock.now().astimezone(UTC)
        today = now.astimezone(self._time_zone).date()
        period = MonthPeriod.parse(month) if month else MonthPeriod.containing(today)
        if period.first_day > today:
            raise FutureMonthError()

        user = await self._load_user(user_id)
        timesheet, schedule = await self._calculate(user, period, today, now)
        response = to_timesheet_response(
            user.id,
            user.full_name,
            self._time_zone.key,
            timesheet,
            await self._closure_of(period),
        )
        return TimesheetView(timesheet=response, schedule=schedule)

    async def month_totals(self, user_id: UUID, period: MonthPeriod) -> TimesheetTotalsDto:
        return (await self.month_summary(user_id, period)).totals

    async def month_summary(self, user_id: UUID, period: MonthPeriod) -> MonthSummary:
        now = self._clock.now().astimezone(UTC)
        today = now.astimezone(self._time_zone).date()
        user = await self._load_user(user_id)
        timesheet, schedule = await self._calculate(user, period, today, now)
        return MonthSummary(totals=to_timesheet_totals_dto(timesheet), schedule=schedule)

    async def assemble_timesheet(
        self, user: User, period: MonthPeriod, first_work_date: date | None
    ) -> AssembledTimesheet:
        now = self._clock.now().astimezone(UTC)
        today = now.astimezone(self._time_zone).date()
        self._first_work_dates[user.id] = first_work_date
        timesheet, _ = await self._calculate(user, period, today, now)
        return AssembledTimesheet(
            days=[to_timesheet_day_dto(day) for day in timesheet.days],
            totals=to_timesheet_totals_dto(timesheet),
        )

    async def _closure_of(self, period: MonthPeriod) -> TimesheetClosureDto | None:
        if self._closed_months is None:
            return None
        closure = await self._closed_months.get_closure(str(period))
        if closure is None:
            return None
        return TimesheetClosureDto(
            closed_at=closure.closed_at, closed_by_name=closure.closed_by_name
        )

    async def _schedule_for(self, user_id: UUID, period: MonthPeriod) -> WorkSchedule:
        if self._closed_months is not None:
            snapshot = await self._closed_months.get_schedule_snapshot(user_id, str(period))
            if snapshot is not None:
                return to_work_schedule(user_id, snapshot)
        return await self._schedules.get_by_user_id(user_id) or default_schedule(user_id)

    async def _load_user(self, user_id: UUID) -> User:
        user = await self._users.get_by_id(user_id)
        if user is None:
            raise UserNotFoundError()
        return user

    async def _calculate(
        self, user: User, period: MonthPeriod, today: date, now: datetime
    ) -> tuple[Timesheet, WorkSchedule]:
        schedule = await self._schedule_for(user.id, period)
        punches = await self._punches.list_by_user_and_period(
            user.id, period.first_day, period.last_day
        )
        punches_by_date: defaultdict[date, list[Punch]] = defaultdict(list)
        for punch in punches:
            punches_by_date[punch.work_date].append(punch)

        absences = (
            await self._absences.list_overlapping(user.id, period.first_day, period.last_day)
            if self._absences is not None
            else []
        )
        holidays = (
            await self._holidays.list_between(period.first_day, period.last_day)
            if self._holidays is not None
            else []
        )

        timesheet = build_timesheet(
            period,
            today,
            now,
            to_workday_rules(schedule),
            punches_by_date,
            self._time_zone.key,
            absences_by_date=to_absences_by_date(period, absences),
            first_punch_date=await self._first_work_date(user.id),
            holidays_by_date=to_holidays_by_date(holidays),
        )
        return timesheet, schedule

    async def _first_work_date(self, user_id: UUID) -> date | None:
        if user_id not in self._first_work_dates:
            self._first_work_dates[user_id] = await self._punches.get_first_work_date(user_id)
        return self._first_work_dates[user_id]
