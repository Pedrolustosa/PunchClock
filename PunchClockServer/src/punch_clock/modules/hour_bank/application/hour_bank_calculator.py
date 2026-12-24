from datetime import UTC, date
from uuid import UUID
from zoneinfo import ZoneInfo

from punch_clock.modules.hour_bank.application.hour_bank_calculation import HourBankCalculation
from punch_clock.modules.hour_bank.application.ports.closed_balance_reader import (
    ClosedBalanceReader,
)
from punch_clock.modules.hour_bank.application.ports.hour_bank_entry_repository import (
    HourBankEntryRepository,
)
from punch_clock.modules.hour_bank.application.ports.month_totals_provider import (
    MonthTotalsProvider,
)
from punch_clock.modules.hour_bank.domain.build_hour_bank import bank_months, build_hour_bank
from punch_clock.modules.timesheets.application.month_period import MonthPeriod
from punch_clock.shared.clock import Clock


class HourBankCalculator:
    def __init__(
        self,
        entries: HourBankEntryRepository,
        month_totals: MonthTotalsProvider,
        clock: Clock,
        time_zone: ZoneInfo,
        closed_balances: ClosedBalanceReader | None = None,
    ) -> None:
        self._entries = entries
        self._month_totals = month_totals
        self._clock = clock
        self._time_zone = time_zone
        self._closed_balances = closed_balances

    def today(self) -> date:
        return self._clock.now().astimezone(UTC).astimezone(self._time_zone).date()

    async def calculate(self, user_id: UUID, first_punch_date: date | None) -> HourBankCalculation:
        today = self.today()
        entries = await self._entries.list_by_user(user_id)

        periods = bank_months(first_punch_date, today, entries)
        keys = [str(period) for period in periods]
        frozen: dict[str, int] = {}
        closed: set[str] = set()
        if self._closed_balances is not None and keys:
            frozen = await self._closed_balances.get_closed_balances(user_id, keys)
            closed = await self._closed_balances.closed_months(keys)

        calculated_by_month: dict[MonthPeriod, int] = {}
        for period in periods:
            key = str(period)
            if key in frozen:
                calculated_by_month[period] = frozen[key]
                continue
            totals = await self._month_totals.month_totals(user_id, period)
            calculated_by_month[period] = totals.balance_seconds

        bank = build_hour_bank(
            first_punch_date,
            today,
            calculated_by_month,
            entries,
            {period for period in periods if str(period) in closed},
        )
        return HourBankCalculation(bank=bank, entries=entries)
