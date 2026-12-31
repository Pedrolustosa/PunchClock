from collections.abc import Sequence
from datetime import date
from uuid import UUID

from punch_clock.modules.schedules.application.dtos.schedule_dto import ScheduleDto
from punch_clock.modules.schedules.application.dtos.schedule_version_dto import (
    ScheduleVersionDto,
)
from punch_clock.modules.schedules.domain.default_schedule import default_schedule
from punch_clock.modules.schedules.domain.schedule_history import upcoming_version
from punch_clock.modules.schedules.domain.schedule_resolver import resolve_schedule_for_date
from punch_clock.modules.schedules.domain.weekday import Weekday
from punch_clock.modules.schedules.domain.work_schedule import WorkSchedule


def ordered_days(schedule: WorkSchedule) -> list[Weekday]:
    return [day for day in Weekday if day in schedule.work_days]


def to_schedule_version_dto(schedule: WorkSchedule) -> ScheduleVersionDto:
    return ScheduleVersionDto(
        user_id=schedule.user_id,
        effective_from=schedule.effective_from,
        start_time=schedule.start_time,
        end_time=schedule.end_time,
        lunch_minutes=schedule.lunch_minutes,
        tolerance_minutes=schedule.tolerance_minutes,
        work_days=ordered_days(schedule),
        daily_minutes=schedule.daily_minutes,
        updated_at=schedule.updated_at,
    )


def to_schedule_dto(
    schedule: WorkSchedule, is_default: bool, upcoming: WorkSchedule | None = None
) -> ScheduleDto:
    return ScheduleDto(
        user_id=schedule.user_id,
        start_time=schedule.start_time,
        end_time=schedule.end_time,
        lunch_minutes=schedule.lunch_minutes,
        tolerance_minutes=schedule.tolerance_minutes,
        work_days=ordered_days(schedule),
        daily_minutes=schedule.daily_minutes,
        is_default=is_default,
        updated_at=schedule.updated_at,
        effective_from=None if is_default else schedule.effective_from,
        upcoming=to_schedule_version_dto(upcoming) if upcoming else None,
    )


def to_current_schedule_dto(
    user_id: UUID, versions: Sequence[WorkSchedule], today: date
) -> ScheduleDto:
    current = resolve_schedule_for_date(versions, today)
    if current is None:
        return to_schedule_dto(default_schedule(user_id), is_default=True)
    return to_schedule_dto(current, is_default=False, upcoming=upcoming_version(versions, today))
