from datetime import datetime, timedelta

from punch_clock.modules.punches.application.day_summary import DayStatus, DaySummary
from punch_clock.modules.team_dashboard.domain.today_rules import TodayRules
from punch_clock.modules.team_dashboard.domain.today_status import TodayStatus

STATUS_BY_PUNCHES: dict[DayStatus, TodayStatus] = {
    DayStatus.WORKING: TodayStatus.WORKING,
    DayStatus.ON_LUNCH: TodayStatus.ON_LUNCH,
    DayStatus.FINISHED: TodayStatus.FINISHED,
}


def classify_today(
    now_local: datetime,
    rules: TodayRules,
    punches_summary: DaySummary,
    is_holiday: bool,
    absence_kind: str | None,
) -> TodayStatus:
    if punches_summary.last_punch_at is not None:
        return STATUS_BY_PUNCHES[punches_summary.status]
    if is_holiday:
        return TodayStatus.HOLIDAY
    if absence_kind is not None:
        return TodayStatus.ABSENT
    if not rules.is_work_day:
        return TodayStatus.DAY_OFF
    current = now_local.replace(tzinfo=None)
    if current >= datetime.combine(current.date(), rules.end_time):
        return TodayStatus.NO_SHOW
    arrival_limit = datetime.combine(current.date(), rules.start_time) + timedelta(
        minutes=rules.tolerance_minutes
    )
    if current > arrival_limit:
        return TodayStatus.LATE
    return TodayStatus.NOT_STARTED
