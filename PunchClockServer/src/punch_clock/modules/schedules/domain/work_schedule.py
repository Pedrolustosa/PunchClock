from dataclasses import dataclass
from datetime import date, datetime, time
from uuid import UUID

from punch_clock.modules.schedules.domain.exceptions import InvalidWorkScheduleError
from punch_clock.modules.schedules.domain.weekday import Weekday

MAX_LUNCH_MINUTES = 240
MAX_TOLERANCE_MINUTES = 60
EPOCH = date(2000, 1, 1)
MIN_EFFECTIVE_FROM = date(2000, 1, 2)
MAX_DAYS_AHEAD = 366


def minutes_of_day(value: time) -> int:
    return value.hour * 60 + value.minute


@dataclass(frozen=True, slots=True)
class WorkSchedule:
    user_id: UUID
    start_time: time
    end_time: time
    lunch_minutes: int
    tolerance_minutes: int
    work_days: frozenset[Weekday]
    updated_at: datetime | None = None
    effective_from: date = EPOCH

    def __post_init__(self) -> None:
        if self.end_time <= self.start_time:
            raise InvalidWorkScheduleError("The end time must be after the start time.")
        if not 0 <= self.lunch_minutes <= MAX_LUNCH_MINUTES:
            raise InvalidWorkScheduleError(
                f"Lunch must be between 0 and {MAX_LUNCH_MINUTES} minutes."
            )
        if self.daily_minutes <= 0:
            raise InvalidWorkScheduleError(
                "Lunch must be shorter than the time between start and end."
            )
        if not 0 <= self.tolerance_minutes <= MAX_TOLERANCE_MINUTES:
            raise InvalidWorkScheduleError(
                f"Tolerance must be between 0 and {MAX_TOLERANCE_MINUTES} minutes."
            )
        if not self.work_days:
            raise InvalidWorkScheduleError("At least one work day is required.")

    @property
    def daily_minutes(self) -> int:
        period = minutes_of_day(self.end_time) - minutes_of_day(self.start_time)
        return period - self.lunch_minutes

    def is_work_day(self, day: date) -> bool:
        return Weekday.from_date(day) in self.work_days
