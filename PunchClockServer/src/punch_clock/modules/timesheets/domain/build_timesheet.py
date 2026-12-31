from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime, timedelta
from operator import attrgetter

from punch_clock.modules.punches.application.day_summary import Punch, PunchType, summarize_day
from punch_clock.modules.schedules.application.work_schedule import Weekday
from punch_clock.modules.timesheets.domain.absence_mark import AbsenceMark
from punch_clock.modules.timesheets.domain.balance_totals import BalanceTotals
from punch_clock.modules.timesheets.domain.calculate_day import calculate_day
from punch_clock.modules.timesheets.domain.day_coverage import DayCoverage
from punch_clock.modules.timesheets.domain.holiday_mark import HolidayMark
from punch_clock.modules.timesheets.domain.month_period import MonthPeriod
from punch_clock.modules.timesheets.domain.timesheet import Timesheet
from punch_clock.modules.timesheets.domain.timesheet_day import TimesheetDay
from punch_clock.modules.timesheets.domain.workday_rules import WorkdayRules


def day_coverage(absence: AbsenceMark | None, holiday: HolidayMark | None) -> DayCoverage:
    if holiday is not None:
        return DayCoverage.EXCUSED
    return absence.coverage if absence else DayCoverage.NONE


def build_day(
    day: date,
    today: date,
    now: datetime,
    rules: WorkdayRules,
    punches: Sequence[Punch],
    time_zone: str,
    absence: AbsenceMark | None = None,
    first_punch_date: date | None = None,
    holiday: HolidayMark | None = None,
) -> TimesheetDay:
    ordered = tuple(sorted(punches, key=attrgetter("punched_at")))
    reference = now if day == today or not ordered else ordered[-1].punched_at
    summary = summarize_day(ordered, reference)
    exit_at = next((punch.punched_at for punch in ordered if punch.type == PunchType.EXIT), None)
    is_past = day < today
    return TimesheetDay(
        day=day,
        weekday=Weekday.from_date(day),
        is_work_day=rules.is_work_day,
        is_today=day == today,
        is_future=day > today,
        punches=ordered,
        worked=summary.worked,
        lunch=summary.lunch,
        is_incomplete=is_past and bool(ordered) and exit_at is None,
        calculation=calculate_day(
            rules,
            int(summary.worked.total_seconds()),
            summary.first_entry_at,
            exit_at,
            exit_at is not None,
            time_zone,
            has_punches=bool(ordered),
            day=day,
            today=today,
            coverage=day_coverage(absence, holiday),
            first_punch_date=first_punch_date,
        ),
        absence=absence,
        holiday=holiday,
    )


def summarize_balance(days: Sequence[TimesheetDay]) -> BalanceTotals:
    counted = [day.calculation for day in days if day.calculation.counts_for_balance]
    balances = [calculation.balance_seconds for calculation in counted]
    return BalanceTotals(
        expected_seconds=sum(calculation.expected_seconds for calculation in counted),
        balance_seconds=sum(balances),
        overtime_seconds=sum(balance for balance in balances if balance > 0),
        deficit_seconds=-sum(balance for balance in balances if balance < 0),
        late_seconds=sum(calculation.late_seconds for calculation in counted),
        early_leave_seconds=sum(calculation.early_leave_seconds for calculation in counted),
        counted_days=len(counted),
    )


def build_timesheet(
    period: MonthPeriod,
    today: date,
    now: datetime,
    rules_by_weekday: Mapping[Weekday, WorkdayRules],
    punches_by_date: Mapping[date, Sequence[Punch]],
    time_zone: str,
    absences_by_date: Mapping[date, AbsenceMark] | None = None,
    first_punch_date: date | None = None,
    holidays_by_date: Mapping[date, HolidayMark] | None = None,
    rules_for_day: Callable[[date], Mapping[Weekday, WorkdayRules]] | None = None,
) -> Timesheet:
    absences = absences_by_date or {}
    holidays = holidays_by_date or {}
    days = tuple(
        build_day(
            day,
            today,
            now,
            (rules_for_day(day) if rules_for_day else rules_by_weekday)[Weekday.from_date(day)],
            punches_by_date.get(day, ()),
            time_zone,
            absences.get(day),
            first_punch_date,
            holidays.get(day),
        )
        for day in period.days()
    )
    return Timesheet(
        period=period,
        days=days,
        worked=sum((day.worked for day in days), timedelta()),
        days_with_records=sum(1 for day in days if day.punches),
        incomplete_days=sum(1 for day in days if day.is_incomplete),
        balance=summarize_balance(days),
        absence_days=sum(1 for day in days if day.absence is not None),
        unjustified_absence_days=sum(1 for day in days if day.calculation.is_unjustified_absence),
        holiday_days=sum(1 for day in days if day.holiday is not None and day.is_work_day),
    )
