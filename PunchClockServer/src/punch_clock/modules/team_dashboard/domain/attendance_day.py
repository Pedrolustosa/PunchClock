from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, slots=True)
class AttendanceDay:
    day: date
    weekday: str
    is_work_day: bool
    is_excused: bool
    has_punches: bool
    is_unjustified_absence: bool
