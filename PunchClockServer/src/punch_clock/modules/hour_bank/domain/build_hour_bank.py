from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from datetime import date, timedelta

from punch_clock.modules.hour_bank.domain.hour_bank import HourBank
from punch_clock.modules.hour_bank.domain.hour_bank_entry import HourBankEntry
from punch_clock.modules.hour_bank.domain.month_balance import MonthBalance
from punch_clock.modules.timesheets.application.month_period import MonthPeriod


def next_month(period: MonthPeriod) -> MonthPeriod:
    return MonthPeriod.containing(period.last_day + timedelta(days=1))


def bank_months(
    first_punch_date: date | None, today: date, entries: Sequence[HourBankEntry]
) -> list[MonthPeriod]:
    starts = [entry.work_date for entry in entries]
    if first_punch_date is not None:
        starts.append(first_punch_date)
    if not starts:
        return []

    current = MonthPeriod.containing(min(starts))
    last = MonthPeriod.containing(today)
    months: list[MonthPeriod] = []
    while current.first_day <= last.first_day:
        months.append(current)
        current = next_month(current)
    return months


def build_hour_bank(
    first_punch_date: date | None,
    today: date,
    calculated_by_month: Mapping[MonthPeriod, int],
    entries: Sequence[HourBankEntry],
    closed_months: Collection[MonthPeriod] = (),
) -> HourBank:
    adjustments_by_month: defaultdict[MonthPeriod, int] = defaultdict(int)
    for entry in entries:
        adjustments_by_month[MonthPeriod.containing(entry.work_date)] += entry.signed_seconds

    cumulative = 0
    balances: list[MonthBalance] = []
    for period in bank_months(first_punch_date, today, entries):
        calculated = calculated_by_month.get(period, 0)
        adjustments = adjustments_by_month.get(period, 0)
        cumulative += calculated + adjustments
        balances.append(
            MonthBalance(
                month=period,
                calculated_seconds=calculated,
                adjustments_seconds=adjustments,
                balance_seconds=calculated + adjustments,
                cumulative_seconds=cumulative,
                is_closed=period in closed_months,
            )
        )

    return HourBank(
        since=balances[0].month if balances else None,
        balance_seconds=cumulative,
        calculated_seconds=sum(month.calculated_seconds for month in balances),
        adjustments_seconds=sum(month.adjustments_seconds for month in balances),
        months=tuple(balances),
    )
