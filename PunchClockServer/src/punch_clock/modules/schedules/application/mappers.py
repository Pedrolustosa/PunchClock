from punch_clock.modules.schedules.application.dtos.schedule_dto import ScheduleDto
from punch_clock.modules.schedules.domain.weekday import Weekday
from punch_clock.modules.schedules.domain.work_schedule import WorkSchedule


def to_schedule_dto(schedule: WorkSchedule, is_default: bool) -> ScheduleDto:
    return ScheduleDto(
        user_id=schedule.user_id,
        start_time=schedule.start_time,
        end_time=schedule.end_time,
        lunch_minutes=schedule.lunch_minutes,
        tolerance_minutes=schedule.tolerance_minutes,
        work_days=[day for day in Weekday if day in schedule.work_days],
        daily_minutes=schedule.daily_minutes,
        is_default=is_default,
        updated_at=schedule.updated_at,
    )
