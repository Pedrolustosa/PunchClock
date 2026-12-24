from dataclasses import dataclass

from punch_clock.modules.timesheets.application.month_period import MonthPeriod


@dataclass(frozen=True, slots=True)
class MonthBalance:
    month: MonthPeriod
    calculated_seconds: int
    adjustments_seconds: int
    balance_seconds: int
    cumulative_seconds: int
    is_closed: bool = False
