from datetime import time
from uuid import UUID

from punch_clock.modules.schedules.domain.weekday import Weekday
from punch_clock.modules.schedules.domain.work_schedule import WorkSchedule

DEFAULT_WORK_DAYS = frozenset(
    {Weekday.MONDAY, Weekday.TUESDAY, Weekday.WEDNESDAY, Weekday.THURSDAY, Weekday.FRIDAY}
)


def default_schedule(user_id: UUID) -> WorkSchedule:
    return WorkSchedule(
        user_id=user_id,
        start_time=time(8, 0),
        end_time=time(17, 0),
        lunch_minutes=60,
        tolerance_minutes=10,
        work_days=DEFAULT_WORK_DAYS,
        updated_at=None,
    )
