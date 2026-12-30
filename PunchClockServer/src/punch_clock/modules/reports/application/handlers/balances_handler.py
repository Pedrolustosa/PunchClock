from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository
from punch_clock.modules.reports.application.employee_loader import load_report_employees
from punch_clock.modules.reports.application.mappers import (
    to_balance_row_dto,
    to_balance_totals_dto,
)
from punch_clock.modules.reports.application.ports.hour_bank_provider import HourBankProvider
from punch_clock.modules.reports.application.queries.balances_query import BalancesQuery
from punch_clock.modules.reports.application.responses.balances_response import (
    BalancesResponse,
)
from punch_clock.modules.reports.domain.hour_bank_balances import BalanceRow, summarize_balances
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.shared.team_access import TeamAccess


class BalancesHandler:
    def __init__(
        self,
        users: UserRepository,
        punches: PunchRepository,
        hour_bank: HourBankProvider,
        team: TeamAccess,
    ) -> None:
        self._team = team
        self._users = users
        self._punches = punches
        self._hour_bank = hour_bank

    async def handle(self, query: BalancesQuery) -> BalancesResponse:
        employees = await load_report_employees(
            self._users, query.filters, await self._team.scope(query.actor)
        )
        first_work_dates = await self._punches.get_first_work_dates()
        calculations = await self._hour_bank.calculate_many(
            {user.id: first_work_dates.get(user.id) for user in employees}
        )

        rows: list[BalanceRow] = []
        for user in employees:
            bank = calculations[user.id].bank
            rows.append(
                BalanceRow(
                    user_id=user.id,
                    full_name=user.full_name,
                    balance_seconds=bank.balance_seconds,
                    calculated_seconds=bank.calculated_seconds,
                    adjustments_seconds=bank.adjustments_seconds,
                    since=str(bank.since) if bank.since else None,
                )
            )

        ordered, totals = summarize_balances(rows, query.sort_by, query.direction)
        by_id = {user.id: user for user in employees}
        return BalancesResponse(
            items=[to_balance_row_dto(row, by_id) for row in ordered],
            totals=to_balance_totals_dto(totals),
        )
