from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta
from operator import attrgetter

from punch_clock.modules.punches.application.day_summary import Punch, PunchType, summarize_day
from punch_clock.modules.schedules.application.work_schedule import Weekday, WorkSchedule
from punch_clock.modules.timesheets.domain.month_period import MonthPeriod
from punch_clock.modules.timesheets.domain.timesheet import Timesheet
from punch_clock.modules.timesheets.domain.timesheet_day import TimesheetDay


def build_day(
    day: date,
    today: date,
    now: datetime,
    schedule: WorkSchedule,
    punches: Sequence[Punch],
) -> TimesheetDay:
    ordered = tuple(sorted(punches, key=attrgetter("punched_at")))
    reference = now if day == today or not ordered else ordered[-1].punched_at
    summary = summarize_day(ordered, reference)
    is_past = day < today
    return TimesheetDay(
        day=day,
        weekday=Weekday.from_date(day),
        is_work_day=schedule.is_work_day(day),
        is_today=day == today,
        is_future=day > today,
        punches=ordered,
        worked=summary.worked,
        lunch=summary.lunch,
        is_incomplete=is_past
        and bool(ordered)
        and all(punch.type != PunchType.EXIT for punch in ordered),
    )


def build_timesheet(
    period: MonthPeriod,
    today: date,
    now: datetime,
    schedule: WorkSchedule,
    punches_by_date: Mapping[date, Sequence[Punch]],
) -> Timesheet:
    days = tuple(
        build_day(day, today, now, schedule, punches_by_date.get(day, ())) for day in period.days()
    )
    return Timesheet(
        period=period,
        days=days,
        worked=sum((day.worked for day in days), timedelta()),
        days_with_records=sum(1 for day in days if day.punches),
        incomplete_days=sum(1 for day in days if day.is_incomplete),
    )
