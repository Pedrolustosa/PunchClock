from dataclasses import dataclass
from datetime import time


@dataclass(frozen=True, slots=True)
class TodayRules:
    is_work_day: bool
    start_time: time
    end_time: time
    tolerance_minutes: int
