from datetime import UTC
from uuid import UUID
from zoneinfo import ZoneInfo

from punch_clock.modules.hour_bank.application.mappers import to_hour_bank_response
from punch_clock.modules.hour_bank.application.ports.closed_balance_reader import (
    ClosedBalanceReader,
)
from punch_clock.modules.hour_bank.application.ports.hour_bank_entry_repository import (
    HourBankEntryRepository,
)
from punch_clock.modules.hour_bank.application.ports.month_totals_provider import (
    MonthTotalsProvider,
)
from punch_clock.modules.hour_bank.application.queries.get_employee_hour_bank_query import (
    GetEmployeeHourBankQuery,
)
from punch_clock.modules.hour_bank.application.queries.get_my_hour_bank_query import (
    GetMyHourBankQuery,
)
from punch_clock.modules.hour_bank.application.responses.hour_bank_response import (
    HourBankResponse,
)
from punch_clock.modules.hour_bank.domain.build_hour_bank import bank_months, build_hour_bank
from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository
from punch_clock.modules.timesheets.application.month_period import MonthPeriod
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import UserNotFoundError
from punch_clock.shared.clock import Clock


class GetHourBankHandler:
    def __init__(
        self,
        users: UserRepository,
        punches: PunchRepository,
        entries: HourBankEntryRepository,
        month_totals: MonthTotalsProvider,
        clock: Clock,
        time_zone: ZoneInfo,
        closed_balances: ClosedBalanceReader | None = None,
    ) -> None:
        self._users = users
        self._punches = punches
        self._entries = entries
        self._month_totals = month_totals
        self._clock = clock
        self._time_zone = time_zone
        self._closed_balances = closed_balances

    async def handle(
        self, query: GetMyHourBankQuery | GetEmployeeHourBankQuery
    ) -> HourBankResponse:
        user = await self._users.get_by_id(query.user_id)
        if user is None:
            raise UserNotFoundError()

        today = self._clock.now().astimezone(UTC).astimezone(self._time_zone).date()
        first_punch_date = await self._punches.get_first_work_date(user.id)
        entries = await self._entries.list_by_user(user.id)

        periods = bank_months(first_punch_date, today, entries)
        keys = [str(period) for period in periods]
        frozen: dict[str, int] = {}
        closed: set[str] = set()
        if self._closed_balances is not None and keys:
            frozen = await self._closed_balances.get_closed_balances(user.id, keys)
            closed = await self._closed_balances.closed_months(keys)

        calculated_by_month: dict[MonthPeriod, int] = {}
        for period in periods:
            key = str(period)
            if key in frozen:
                calculated_by_month[period] = frozen[key]
                continue
            totals = await self._month_totals.month_totals(user.id, period)
            calculated_by_month[period] = totals.balance_seconds

        bank = build_hour_bank(
            first_punch_date,
            today,
            calculated_by_month,
            entries,
            {period for period in periods if str(period) in closed},
        )
        names: dict[UUID, str] = {}
        if entries:
            names = {
                candidate.id: candidate.full_name for candidate in await self._users.list_all()
            }
        return to_hour_bank_response(
            user.id, user.full_name, self._time_zone.key, bank, entries, names
        )
