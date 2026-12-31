import re
from datetime import date, time
from typing import Annotated, Any

from pydantic import BeforeValidator, Field, ValidationInfo, field_validator

from punch_clock.modules.schedules.domain.weekday import Weekday
from punch_clock.modules.schedules.domain.work_schedule import (
    MAX_LUNCH_MINUTES,
    MAX_TOLERANCE_MINUTES,
    MIN_EFFECTIVE_FROM,
    minutes_of_day,
)
from punch_clock.shared.schemas import CamelModel

WALL_TIME_PATTERN = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def parse_wall_time(value: Any) -> time:
    if not isinstance(value, str) or not WALL_TIME_PATTERN.fullmatch(value):
        raise ValueError("Time must use the HH:MM format, from 00:00 to 23:59.")
    hours, minutes = value.split(":")
    return time(int(hours), int(minutes))


WallTime = Annotated[time, BeforeValidator(parse_wall_time)]


class UpsertScheduleRequest(CamelModel):
    start_time: WallTime
    end_time: WallTime
    lunch_minutes: int = Field(ge=0, le=MAX_LUNCH_MINUTES)
    tolerance_minutes: int = Field(ge=0, le=MAX_TOLERANCE_MINUTES)
    work_days: list[Weekday] = Field(min_length=1)
    effective_from: date | None = Field(default=None, ge=MIN_EFFECTIVE_FROM)

    @field_validator("end_time")
    @classmethod
    def check_end_after_start(cls, value: time, info: ValidationInfo) -> time:
        start_time = info.data.get("start_time")
        if start_time is not None and value <= start_time:
            raise ValueError("The end time must be after the start time.")
        return value

    @field_validator("lunch_minutes")
    @classmethod
    def check_lunch_shorter_than_period(cls, value: int, info: ValidationInfo) -> int:
        start_time = info.data.get("start_time")
        end_time = info.data.get("end_time")
        if start_time is None or end_time is None:
            return value
        if value >= minutes_of_day(end_time) - minutes_of_day(start_time):
            raise ValueError("Lunch must be shorter than the time between start and end.")
        return value

    @field_validator("work_days")
    @classmethod
    def remove_duplicate_days(cls, value: list[Weekday]) -> list[Weekday]:
        return list(dict.fromkeys(value))
