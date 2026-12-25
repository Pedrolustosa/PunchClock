from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from datetime import date
from uuid import UUID
from zoneinfo import ZoneInfo

from punch_clock.modules.absences.application.absence_marks import UserAbsenceMark
from punch_clock.modules.inconsistencies.domain.day_punches import DayPunches, LocalPunch
from punch_clock.modules.punches.application.day_validation import Punch
from punch_clock.modules.schedules.application.work_schedule import WorkSchedule, default_schedule


def absence_on(marks: Sequence[UserAbsenceMark], day: date) -> str | None:
    covering = [mark for mark in marks if mark.start_date <= day <= mark.end_date]
    return covering[0].kind.value if covering else None


def build_days(
    punches: Iterable[Punch],
    schedules: Mapping[UUID, WorkSchedule],
    absences: Iterable[UserAbsenceMark],
    holidays: Collection[date],
    time_zone: ZoneInfo,
) -> list[DayPunches]:
    grouped: defaultdict[tuple[UUID, date], list[Punch]] = defaultdict(list)
    for punch in punches:
        grouped[(punch.user_id, punch.work_date)].append(punch)
    marks_by_user: defaultdict[UUID, list[UserAbsenceMark]] = defaultdict(list)
    for mark in absences:
        marks_by_user[mark.user_id].append(mark)

    days: list[DayPunches] = []
    for (user_id, work_date), items in sorted(grouped.items(), key=lambda pair: pair[0][1]):
        schedule = schedules.get(user_id) or default_schedule(user_id)
        absence_kind = absence_on(marks_by_user[user_id], work_date)
        is_holiday = work_date in holidays
        is_work_day = schedule.is_work_day(work_date) and not is_holiday
        expected_lunch = (
            schedule.lunch_minutes
            if is_work_day and absence_kind is None and schedule.lunch_minutes > 0
            else None
        )
        ordered = sorted(items, key=lambda punch: punch.punched_at)
        days.append(
            DayPunches(
                user_id=user_id,
                work_date=work_date,
                punches=tuple(
                    LocalPunch(type=punch.type.value, at=punch.punched_at.astimezone(time_zone))
                    for punch in ordered
                ),
                is_work_day=is_work_day,
                is_holiday=is_holiday,
                expected_lunch_minutes=expected_lunch,
                absence_kind=absence_kind,
            )
        )
    return days
