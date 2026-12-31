from collections import defaultdict
from collections.abc import Callable, Collection, Mapping, Sequence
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
from punch_clock.modules.schedules.application.schedule_provider import ScheduleProvider
from punch_clock.modules.schedules.application.work_schedule import Weekday, WorkSchedule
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
from punch_clock.modules.timesheets.domain.workday_rules import WorkdayRules
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import UserNotFoundError
from punch_clock.modules.users.domain.user import User
from punch_clock.shared.clock import Clock
from punch_clock.shared.geolocation import LocationSummary, PunchLocationReader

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


type Segments = list[tuple[date, WorkSchedule]]


def to_work_schedule(user_id: UUID, snapshot: ScheduleSnapshot) -> WorkSchedule:
    return WorkSchedule(
        user_id=user_id,
        start_time=snapshot.start_time,
        end_time=snapshot.end_time,
        lunch_minutes=snapshot.lunch_minutes,
        tolerance_minutes=snapshot.tolerance_minutes,
        work_days=snapshot.work_days,
    )


def snapshot_segments(user_id: UUID, snapshot: ScheduleSnapshot, period: MonthPeriod) -> Segments:
    segments: Segments = [(period.first_day, to_work_schedule(user_id, snapshot))]
    for change in sorted(snapshot.changes, key=lambda item: item.effective_from):
        segments.append(
            (
                change.effective_from,
                WorkSchedule(
                    user_id=user_id,
                    start_time=change.start_time,
                    end_time=change.end_time,
                    lunch_minutes=change.lunch_minutes,
                    tolerance_minutes=change.tolerance_minutes,
                    work_days=change.work_days,
                    effective_from=change.effective_from,
                ),
            )
        )
    return segments


def schedule_at(segments: Segments, day: date) -> WorkSchedule:
    started = [schedule for start, schedule in segments if start <= day]
    return started[-1] if started else segments[0][1]


def rules_lookup(
    segments: Segments,
) -> Callable[[date], Mapping[Weekday, WorkdayRules]] | None:
    if len(segments) == 1:
        return None
    rules = [(start, to_workday_rules(schedule)) for start, schedule in segments]

    def for_day(day: date) -> Mapping[Weekday, WorkdayRules]:
        started = [item for start, item in rules if start <= day]
        return started[-1] if started else rules[0][1]

    return for_day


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
        locations: PunchLocationReader | None = None,
    ) -> None:
        self._users = users
        self._schedules = schedules
        self._punches = punches
        self._clock = clock
        self._time_zone = time_zone
        self._absences = absences
        self._holidays = holidays
        self._closed_months = closed_months
        self._locations = locations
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
        timesheet, segments = await self._calculate(user, period, today, now)
        response = to_timesheet_response(
            user.id,
            user.full_name,
            self._time_zone.key,
            timesheet,
            await self._closure_of(period),
            await self._locations_of(timesheet),
        )
        return TimesheetView(
            timesheet=response, schedule=schedule_at(segments, min(today, period.last_day))
        )

    async def month_totals(self, user_id: UUID, period: MonthPeriod) -> TimesheetTotalsDto:
        return (await self.month_summary(user_id, period)).totals

    async def month_summary(self, user_id: UUID, period: MonthPeriod) -> MonthSummary:
        now = self._clock.now().astimezone(UTC)
        today = now.astimezone(self._time_zone).date()
        user = await self._load_user(user_id)
        timesheet, segments = await self._calculate(user, period, today, now)
        return MonthSummary(
            totals=to_timesheet_totals_dto(timesheet),
            schedule=segments[0][1],
            schedule_changes=tuple(schedule for _, schedule in segments[1:]),
        )

    async def month_totals_for(
        self,
        requests: Collection[tuple[UUID, MonthPeriod]],
        first_work_dates: Mapping[UUID, date | None],
    ) -> dict[tuple[UUID, MonthPeriod], TimesheetTotalsDto]:
        now = self._clock.now().astimezone(UTC)
        today = now.astimezone(self._time_zone).date()
        calculated = await self._calculate_many(requests, first_work_dates, today, now)
        return {
            key: to_timesheet_totals_dto(timesheet) for key, (timesheet, _) in calculated.items()
        }

    async def assemble_timesheet(
        self, user: User, period: MonthPeriod, first_work_date: date | None
    ) -> AssembledTimesheet:
        return (await self.assemble_timesheets([user], period, {user.id: first_work_date}))[user.id]

    async def assemble_timesheets(
        self,
        users: Sequence[User],
        period: MonthPeriod,
        first_work_dates: Mapping[UUID, date | None],
    ) -> dict[UUID, AssembledTimesheet]:
        now = self._clock.now().astimezone(UTC)
        today = now.astimezone(self._time_zone).date()
        calculated = await self._calculate_many(
            [(user.id, period) for user in users], first_work_dates, today, now
        )
        return {
            user_id: AssembledTimesheet(
                days=[to_timesheet_day_dto(day) for day in timesheet.days],
                totals=to_timesheet_totals_dto(timesheet),
            )
            for (user_id, _), (timesheet, _) in calculated.items()
        }

    async def _locations_of(self, timesheet: Timesheet) -> dict[UUID, LocationSummary]:
        if self._locations is None:
            return {}
        punch_ids = [punch.id for day in timesheet.days for punch in day.punches]
        return await self._locations.get_for_punches(punch_ids) if punch_ids else {}

    async def _closure_of(self, period: MonthPeriod) -> TimesheetClosureDto | None:
        if self._closed_months is None:
            return None
        closure = await self._closed_months.get_closure(str(period))
        if closure is None:
            return None
        return TimesheetClosureDto(
            closed_at=closure.closed_at, closed_by_name=closure.closed_by_name
        )

    async def _load_user(self, user_id: UUID) -> User:
        user = await self._users.get_by_id(user_id)
        if user is None:
            raise UserNotFoundError()
        return user

    async def _calculate(
        self, user: User, period: MonthPeriod, today: date, now: datetime
    ) -> tuple[Timesheet, Segments]:
        first_work_dates = {user.id: await self._first_work_date(user.id)}
        calculated = await self._calculate_many([(user.id, period)], first_work_dates, today, now)
        return calculated[(user.id, period)]

    async def _calculate_many(
        self,
        requests: Collection[tuple[UUID, MonthPeriod]],
        first_work_dates: Mapping[UUID, date | None],
        today: date,
        now: datetime,
    ) -> dict[tuple[UUID, MonthPeriod], tuple[Timesheet, Segments]]:
        keys = list(dict.fromkeys(requests))
        if not keys:
            return {}
        user_ids = {user_id for user_id, _ in keys}
        start = min(period.first_day for _, period in keys)
        end = max(period.last_day for _, period in keys)

        snapshots = (
            await self._closed_months.get_schedule_snapshots(
                user_ids, {str(period) for _, period in keys}
            )
            if self._closed_months is not None
            else {}
        )
        schedules = await ScheduleProvider(self._schedules).schedules_for_range(
            user_ids, start, end
        )

        punches_by_user: defaultdict[UUID, defaultdict[date, list[Punch]]] = defaultdict(
            lambda: defaultdict(list)
        )
        for punch in await self._punches.list_by_users_and_period(user_ids, start, end):
            punches_by_user[punch.user_id][punch.work_date].append(punch)

        absences_by_user: defaultdict[UUID, list[AbsenceRecord]] = defaultdict(list)
        if self._absences is not None:
            for absence in await self._absences.list_overlapping_for_users(user_ids, start, end):
                absences_by_user[absence.user_id].append(absence)

        holidays = (
            await self._holidays.list_between(start, end) if self._holidays is not None else []
        )

        calculated: dict[tuple[UUID, MonthPeriod], tuple[Timesheet, Segments]] = {}
        for user_id, period in keys:
            snapshot = snapshots.get((user_id, str(period)))
            segments = (
                snapshot_segments(user_id, snapshot, period)
                if snapshot is not None
                else schedules.segments(user_id, period.first_day, period.last_day)
            )
            user_punches = punches_by_user[user_id]
            timesheet = build_timesheet(
                period,
                today,
                now,
                to_workday_rules(segments[0][1]),
                {
                    day: punches
                    for day, punches in user_punches.items()
                    if period.first_day <= day <= period.last_day
                },
                self._time_zone.key,
                absences_by_date=to_absences_by_date(period, absences_by_user[user_id]),
                first_punch_date=first_work_dates.get(user_id),
                holidays_by_date=to_holidays_by_date(
                    [
                        holiday
                        for holiday in holidays
                        if period.first_day <= holiday.date <= period.last_day
                    ]
                ),
                rules_for_day=rules_lookup(segments),
            )
            calculated[(user_id, period)] = (timesheet, segments)
        return calculated

    async def _first_work_date(self, user_id: UUID) -> date | None:
        if user_id not in self._first_work_dates:
            self._first_work_dates[user_id] = await self._punches.get_first_work_date(user_id)
        return self._first_work_dates[user_id]
