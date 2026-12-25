from uuid import UUID
from zoneinfo import ZoneInfo

from punch_clock.modules.hour_bank.application.hour_bank_calculator import HourBankCalculator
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
from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import UserNotFoundError
from punch_clock.shared.clock import Clock
from punch_clock.shared.team_access import TeamAccess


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
        *,
        team: TeamAccess,
    ) -> None:
        self._users = users
        self._team = team
        self._punches = punches
        self._time_zone = time_zone
        self._calculator = HourBankCalculator(
            entries, month_totals, clock, time_zone, closed_balances
        )

    async def handle(
        self, query: GetMyHourBankQuery | GetEmployeeHourBankQuery
    ) -> HourBankResponse:
        if isinstance(query, GetEmployeeHourBankQuery):
            await self._team.ensure_can_access(query.actor, query.user_id)
        user = await self._users.get_by_id(query.user_id)
        if user is None:
            raise UserNotFoundError()

        first_punch_date = await self._punches.get_first_work_date(user.id)
        calculation = await self._calculator.calculate(user.id, first_punch_date)
        entries = calculation.entries

        names: dict[UUID, str] = {}
        if entries:
            names = {
                candidate.id: candidate.full_name for candidate in await self._users.list_all()
            }
        return to_hour_bank_response(
            user.id, user.full_name, self._time_zone.key, calculation.bank, entries, names
        )
