from dataclasses import dataclass
from datetime import date, time
from uuid import UUID

from punch_clock.modules.schedules.domain.weekday import Weekday


@dataclass(frozen=True, slots=True)
class UpsertScheduleCommand:
    user_id: UUID
    start_time: time
    end_time: time
    lunch_minutes: int
    tolerance_minutes: int
    work_days: tuple[Weekday, ...]
    actor_id: UUID | None = None
    effective_from: date | None = None
