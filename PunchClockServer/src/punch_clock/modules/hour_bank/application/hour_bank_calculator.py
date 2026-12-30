from collections import defaultdict
from collections.abc import Mapping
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
from punch_clock.modules.hour_bank.domain.hour_bank_entry import HourBankEntry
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
        return (await self.calculate_many({user_id: first_punch_date}))[user_id]

    async def calculate_many(
        self, first_punch_dates: Mapping[UUID, date | None]
    ) -> dict[UUID, HourBankCalculation]:
        if not first_punch_dates:
            return {}
        today = self.today()
        user_ids = list(first_punch_dates)
        entries_by_user: defaultdict[UUID, list[HourBankEntry]] = defaultdict(list)
        for entry in await self._entries.list_by_users(user_ids):
            entries_by_user[entry.user_id].append(entry)

        periods_by_user = {
            user_id: bank_months(first_punch_dates[user_id], today, entries_by_user[user_id])
            for user_id in user_ids
        }
        keys = sorted({str(period) for periods in periods_by_user.values() for period in periods})
        frozen: dict[UUID, dict[str, int]] = {}
        closed: set[str] = set()
        if self._closed_balances is not None and keys:
            frozen = await self._closed_balances.get_closed_balances_for_users(user_ids, keys)
            closed = await self._closed_balances.closed_months(keys)

        pending = [
            (user_id, period)
            for user_id, periods in periods_by_user.items()
            for period in periods
            if str(period) not in frozen.get(user_id, {})
        ]
        totals = (
            await self._month_totals.month_totals_for(pending, first_punch_dates) if pending else {}
        )

        calculations: dict[UUID, HourBankCalculation] = {}
        for user_id, periods in periods_by_user.items():
            user_frozen = frozen.get(user_id, {})
            calculated_by_month: dict[MonthPeriod, int] = {
                period: user_frozen[str(period)]
                if str(period) in user_frozen
                else totals[(user_id, period)].balance_seconds
                for period in periods
            }
            entries = entries_by_user[user_id]
            bank = build_hour_bank(
                first_punch_dates[user_id],
                today,
                calculated_by_month,
                entries,
                {period for period in periods if str(period) in closed},
            )
            calculations[user_id] = HourBankCalculation(bank=bank, entries=entries)
        return calculations
