from dataclasses import dataclass
from datetime import timedelta

from punch_clock.modules.timesheets.domain.balance_totals import BalanceTotals
from punch_clock.modules.timesheets.domain.month_period import MonthPeriod
from punch_clock.modules.timesheets.domain.timesheet_day import TimesheetDay


@dataclass(frozen=True, slots=True)
class Timesheet:
    period: MonthPeriod
    days: tuple[TimesheetDay, ...]
    worked: timedelta
    days_with_records: int
    incomplete_days: int
    balance: BalanceTotals
    absence_days: int = 0
    unjustified_absence_days: int = 0
    holiday_days: int = 0
