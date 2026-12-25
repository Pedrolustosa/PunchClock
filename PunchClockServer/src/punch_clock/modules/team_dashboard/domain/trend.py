from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from uuid import UUID

from punch_clock.modules.schedules.application.work_schedule import Weekday
from punch_clock.modules.team_dashboard.domain.attendance_day import AttendanceDay
from punch_clock.modules.team_dashboard.domain.trend_day import TrendDay


def build_trend(
    days_by_user: Mapping[UUID, Sequence[AttendanceDay]],
    cohort_dates: Mapping[UUID, date],
    date_from: date,
    date_to: date,
) -> list[TrendDay]:
    indexed = {user_id: {day.day: day for day in days} for user_id, days in days_by_user.items()}
    trend: list[TrendDay] = []
    current = date_from
    while current <= date_to:
        present = absent = excused = 0
        for user_id, days in indexed.items():
            first = cohort_dates.get(user_id)
            day = days.get(current)
            if first is None or first > current or day is None or not day.is_work_day:
                continue
            if day.is_excused:
                excused += 1
            elif day.has_punches:
                present += 1
            elif day.is_unjustified_absence:
                absent += 1
        item = TrendDay(current, Weekday.from_date(current).value, present, absent, excused)
        if item.total:
            trend.append(item)
        current += timedelta(days=1)
    return trend
