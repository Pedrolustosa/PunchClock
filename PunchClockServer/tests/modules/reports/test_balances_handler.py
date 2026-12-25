from datetime import date

from punch_clock.modules.hour_bank.application.handlers.get_hour_bank_handler import (
    GetHourBankHandler,
)
from punch_clock.modules.hour_bank.application.queries.get_employee_hour_bank_query import (
    GetEmployeeHourBankQuery,
)
from punch_clock.modules.hour_bank.domain.entry_kind import EntryKind
from punch_clock.modules.reports.application.employee_filter import EmployeeFilter
from punch_clock.modules.reports.application.queries.balances_query import BalancesQuery
from punch_clock.modules.reports.domain.balance_sort import BalanceSort
from punch_clock.modules.reports.domain.sort_direction import SortDirection
from punch_clock.modules.users.domain.employee_status import EmployeeStatus
from tests.fakes import FakeTeamAccess, admin_actor
from tests.modules.hour_bank.helpers import make_entry
from tests.modules.reports.helpers import ADMIN, BRUNO, DORA, RECIFE, ReportScenario


async def test_each_row_matches_the_hour_bank_screen() -> None:
    scenario = ReportScenario()
    await scenario.entries.add(
        make_entry(
            user_id=BRUNO.id, kind=EntryKind.CREDIT, minutes=120, work_date=date(2026, 11, 20)
        )
    )

    result = await scenario.balances().handle(BalancesQuery(actor=admin_actor()))

    screen = GetHourBankHandler(
        scenario.users,
        scenario.punches,
        scenario.entries,
        scenario.timesheets(),
        scenario.clock,
        RECIFE,
        team=FakeTeamAccess(scenario.users),
    )
    for item in result.items:
        bank = await screen.handle(
            GetEmployeeHourBankQuery(user_id=item.employee.id, actor=admin_actor())
        )
        assert (
            item.balance_seconds,
            item.calculated_seconds,
            item.adjustments_seconds,
            item.since,
        ) == (
            bank.balance_seconds,
            bank.calculated_seconds,
            bank.adjustments_seconds,
            bank.since,
        )
    bruno = next(item for item in result.items if item.employee.id == BRUNO.id)
    assert bruno.adjustments_seconds == 7200
    assert scenario.users.report_queries == 1


async def test_employee_without_records_has_zero_balance() -> None:
    result = await ReportScenario().balances().handle(BalancesQuery(actor=admin_actor()))

    dora = next(item for item in result.items if item.employee.id == DORA.id)
    assert (dora.balance_seconds, dora.calculated_seconds, dora.adjustments_seconds) == (0, 0, 0)
    assert dora.since is None
    assert ADMIN.id in {item.employee.id for item in result.items}


async def test_totals_split_positive_negative_and_net() -> None:
    result = await ReportScenario().balances().handle(BalancesQuery(actor=admin_actor()))

    balances = [item.balance_seconds for item in result.items]
    assert result.totals.positive_seconds == sum(value for value in balances if value > 0)
    assert result.totals.negative_seconds == sum(value for value in balances if value < 0)
    assert result.totals.net_seconds == sum(balances)
    assert result.totals.employee_count == len(balances) == 6


async def test_sorts_by_balance_with_name_tiebreak() -> None:
    result = (
        await ReportScenario()
        .balances()
        .handle(
            BalancesQuery(
                sort_by=BalanceSort.BALANCE, direction=SortDirection.DESC, actor=admin_actor()
            )
        )
    )

    keys = [(item.balance_seconds, item.employee.full_name) for item in result.items]
    assert keys == sorted(keys, key=lambda key: (-key[0], key[1].casefold()))


async def test_applies_employee_filters() -> None:
    result = (
        await ReportScenario()
        .balances()
        .handle(
            BalancesQuery(
                filters=EmployeeFilter(status=EmployeeStatus.INACTIVE), actor=admin_actor()
            )
        )
    )

    assert [item.employee.full_name for item in result.items] == ["Caio Reis"]
