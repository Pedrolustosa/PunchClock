from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TodayCounts:
    working: int
    on_lunch: int
    finished: int
    late: int
    no_show: int
    not_started: int
    absent: int
    holiday: int
    day_off: int
    total: int
    expected_today: int
