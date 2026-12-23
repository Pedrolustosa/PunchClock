from dataclasses import dataclass

from punch_clock.modules.hour_bank.domain.month_balance import MonthBalance
from punch_clock.modules.timesheets.application.month_period import MonthPeriod


@dataclass(frozen=True, slots=True)
class HourBank:
    since: MonthPeriod | None
    balance_seconds: int
    calculated_seconds: int
    adjustments_seconds: int
    months: tuple[MonthBalance, ...]
