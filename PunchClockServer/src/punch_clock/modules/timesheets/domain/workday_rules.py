from dataclasses import dataclass
from datetime import time


@dataclass(frozen=True, slots=True)
class WorkdayRules:
    is_work_day: bool
    start_time: time
    end_time: time
    expected_seconds: int
    tolerance_seconds: int
