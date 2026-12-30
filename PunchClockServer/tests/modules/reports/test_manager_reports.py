from dataclasses import replace
from datetime import date
from uuid import uuid4

import pytest

from punch_clock.modules.exports.application.queries.export_balances_query import (
    ExportBalancesQuery,
)
from punch_clock.modules.exports.application.queries.export_monthly_summary_query import (
    ExportMonthlySummaryQuery,
)
from punch_clock.modules.exports.application.queries.export_occurrences_query import (
    ExportOccurrencesQuery,
)
from punch_clock.modules.exports.application.queries.export_timesheet_query import (
    ExportTimesheetQuery,
)
from punch_clock.modules.exports.domain.export_format import ExportFormat
from punch_clock.modules.hour_bank.application.handlers.get_hour_bank_handler import (
    GetHourBankHandler,
)
from punch_clock.modules.hour_bank.application.queries.get_employee_hour_bank_query import (
    GetEmployeeHourBankQuery,
)
from punch_clock.modules.reports.application.employee_filter import EmployeeFilter
from punch_clock.modules.reports.application.employee_loader import MAX_REPORT_EMPLOYEES
from punch_clock.modules.reports.application.handlers.report_filters_handler import (
    ReportFiltersHandler,
)
from punch_clock.modules.reports.application.queries.balances_query import BalancesQuery
from punch_clock.modules.reports.application.queries.monthly_summary_query import (
    MonthlySummaryQuery,
)
from punch_clock.modules.reports.application.queries.occurrences_query import OccurrencesQuery
from punch_clock.modules.reports.application.queries.report_filters_query import (
    ReportFiltersQuery,
)
from punch_clock.modules.reports.domain.exceptions import ReportTooLargeError
from punch_clock.modules.timesheets.application.handlers.get_employee_timesheet_handler import (
    GetEmployeeTimesheetHandler,
)
from punch_clock.modules.timesheets.application.queries.get_employee_timesheet_query import (
    GetEmployeeTimesheetQuery,
)
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.shared.audit import AuditAction
from punch_clock.shared.team_access import Actor, NotInTeamError
from tests.fakes import FakeTeamAccess, actor_of, make_user
from tests.modules.audit.helpers import only_event
from tests.modules.exports.helpers import JOSE, ExportScenario
from tests.modules.reports.helpers import ADMIN, ANA, BRUNO, CAIO, DORA, EVA, employee
from tests.modules.timesheets.helpers import RECIFE

MANAGER_A = make_user(
    email="gestora.a@empresa.dev",
    full_name="Gestora A",
    roles=(UserRole.MANAGER, UserRole.EMPLOYEE),
)
MANAGER_B = make_user(
    email="gestor.b@empresa.dev", full_name="Gestor B", roles=(UserRole.MANAGER, UserRole.EMPLOYEE)
)
TEAM_A = {ANA.id, CAIO.id, JOSE.id}
TEAM_B = {BRUNO.id, EVA.id}


def team_scenario() -> ExportScenario:
    people = [
        ADMIN,
        MANAGER_A,
        MANAGER_B,
        replace(ANA, manager_id=MANAGER_A.id),
        replace(CAIO, manager_id=MANAGER_A.id),
        replace(JOSE, manager_id=MANAGER_A.id),
        replace(BRUNO, manager_id=MANAGER_B.id),
        replace(EVA, manager_id=MANAGER_B.id),
        DORA,
    ]
    scenario = ExportScenario(users=people)
    return scenario


def ids(items) -> set:
    return {item.employee.id for item in items}


async def monthly(scenario: ExportScenario, actor: Actor):
    return await scenario.monthly().handle(MonthlySummaryQuery(month="2026-11", actor=actor))


async def test_monthly_summary_is_computed_only_over_the_team() -> None:
    scenario = team_scenario()

    everyone = await monthly(scenario, actor_of(ADMIN))
    team_a = await monthly(scenario, actor_of(MANAGER_A))
    team_b = await monthly(scenario, actor_of(MANAGER_B))

    assert ids(team_a.items) == ids(everyone.items) & TEAM_A
    assert ids(team_b.items) == ids(everyone.items) & TEAM_B
    assert team_a.totals.employee_count == len(team_a.items)
    assert team_a.totals.worked_seconds == sum(item.worked_seconds for item in team_a.items)
    assert team_a.totals.worked_seconds < everyone.totals.worked_seconds


async def test_user_without_team_gets_empty_report() -> None:
    scenario = team_scenario()

    result = await monthly(scenario, actor_of(DORA))

    assert (result.items, result.totals.employee_count) == ([], 0)


async def test_occurrences_and_balances_are_scoped() -> None:
    scenario = team_scenario()
    period = {"date_from": date(2026, 11, 1), "date_to": date(2026, 11, 30)}

    occurrences_a = await scenario.occurrences().handle(
        OccurrencesQuery(**period, page_size=100, actor=actor_of(MANAGER_A))
    )
    occurrences_b = await scenario.occurrences().handle(
        OccurrencesQuery(**period, page_size=100, actor=actor_of(MANAGER_B))
    )
    balances_b = await scenario.balances().handle(BalancesQuery(actor=actor_of(MANAGER_B)))

    assert ids(occurrences_a.items) <= TEAM_A
    assert BRUNO.id in ids(occurrences_b.items)
    assert ids(occurrences_b.items) <= TEAM_B
    assert ids(balances_b.items) == TEAM_B
    assert balances_b.totals.employee_count == 2


async def test_filters_apply_inside_the_team() -> None:
    scenario = team_scenario()

    result = await scenario.balances().handle(
        BalancesQuery(filters=EmployeeFilter(department="RH"), actor=actor_of(MANAGER_A))
    )

    assert result.items == []


async def test_departments_are_only_the_teams() -> None:
    scenario = team_scenario()
    handler = ReportFiltersHandler(scenario.users, FakeTeamAccess(scenario.users))

    team_a = await handler.handle(ReportFiltersQuery(actor=actor_of(MANAGER_A)))
    team_b = await handler.handle(ReportFiltersQuery(actor=actor_of(MANAGER_B)))
    nobody = await handler.handle(ReportFiltersQuery(actor=actor_of(DORA)))
    everyone = await handler.handle(ReportFiltersQuery(actor=actor_of(ADMIN)))

    assert team_b.departments == ["RH"]
    assert set(team_a.departments) <= {"TI", "ti", JOSE.department}
    assert "RH" not in team_a.departments
    assert nobody.departments == []
    assert set(everyone.departments) >= {"TI", "RH", "Financeiro"}


async def test_report_limit_counts_only_the_team() -> None:
    crowd = [
        employee(f"Pessoa {index:03}", f"p{index}@empresa.dev", "TI", f"P-{index}")
        for index in range(MAX_REPORT_EMPLOYEES + 1)
    ]
    team = [replace(person, manager_id=MANAGER_A.id) for person in crowd[:MAX_REPORT_EMPLOYEES]]
    scenario = ExportScenario(
        users=[ADMIN, MANAGER_A, MANAGER_B, *team, *crowd[MAX_REPORT_EMPLOYEES:]], punches=[]
    )

    result = await scenario.balances().handle(BalancesQuery(actor=actor_of(MANAGER_A)))
    with pytest.raises(ReportTooLargeError):
        await scenario.balances().handle(BalancesQuery(actor=actor_of(ADMIN)))

    assert result.totals.employee_count == MAX_REPORT_EMPLOYEES


async def test_manager_reads_team_timesheet_and_hour_bank() -> None:
    scenario = team_scenario()
    team = FakeTeamAccess(scenario.users)
    timesheets = GetEmployeeTimesheetHandler(scenario.timesheets(), team)
    hour_bank = GetHourBankHandler(
        scenario.users,
        scenario.punches,
        scenario.entries,
        scenario.timesheets(),
        scenario.clock,
        RECIFE,
        team=team,
    )

    sheet = await timesheets.handle(
        GetEmployeeTimesheetQuery(user_id=ANA.id, month="2026-11", actor=actor_of(MANAGER_A))
    )
    bank = await hour_bank.handle(GetEmployeeHourBankQuery(ANA.id, actor=actor_of(MANAGER_A)))
    inactive = await hour_bank.handle(GetEmployeeHourBankQuery(CAIO.id, actor=actor_of(MANAGER_A)))

    assert (sheet.user_id, bank.user_id, inactive.user_id) == (ANA.id, ANA.id, CAIO.id)
    for user_id in [BRUNO.id, MANAGER_A.id, uuid4()]:
        with pytest.raises(NotInTeamError):
            await timesheets.handle(
                GetEmployeeTimesheetQuery(
                    user_id=user_id, month="2026-11", actor=actor_of(MANAGER_A)
                )
            )
        with pytest.raises(NotInTeamError):
            await hour_bank.handle(GetEmployeeHourBankQuery(user_id, actor=actor_of(MANAGER_A)))


async def test_manager_exports_team_timesheet_as_actor() -> None:
    scenario = team_scenario()

    exported = await scenario.export_timesheet().handle(
        ExportTimesheetQuery(
            actor=actor_of(MANAGER_A), user_id=JOSE.id, month="2026-11", format=ExportFormat.CSV
        )
    )

    assert exported.content
    event = only_event(scenario.audit, AuditAction.EXPORT_GENERATED)
    assert (event.actor_id, event.subject_user_id) == (MANAGER_A.id, JOSE.id)


async def test_manager_cannot_export_outside_team_but_can_export_own() -> None:
    scenario = team_scenario()

    with pytest.raises(NotInTeamError):
        await scenario.export_timesheet().handle(
            ExportTimesheetQuery(
                actor=actor_of(MANAGER_B), user_id=JOSE.id, month="2026-11", format=ExportFormat.CSV
            )
        )
    own = await scenario.export_timesheet().handle(
        ExportTimesheetQuery(
            actor=actor_of(MANAGER_B), user_id=MANAGER_B.id, month=None, format=ExportFormat.CSV
        )
    )

    assert own.content
    assert [event.actor_id for event in scenario.audit.events] == [MANAGER_B.id]


async def test_report_exports_contain_only_the_team() -> None:
    scenario = team_scenario()
    actor = actor_of(MANAGER_B)

    monthly_file = await scenario.export_monthly().handle(
        ExportMonthlySummaryQuery(
            actor=actor,
            report=MonthlySummaryQuery(month="2026-11", actor=actor),
            format=ExportFormat.CSV,
        )
    )
    balances_file = await scenario.export_balances().handle(
        ExportBalancesQuery(actor=actor, report=BalancesQuery(actor=actor), format=ExportFormat.CSV)
    )
    occurrences_file = await scenario.export_occurrences().handle(
        ExportOccurrencesQuery(
            actor=actor,
            date_from=date(2026, 11, 1),
            date_to=date(2026, 11, 30),
            format=ExportFormat.CSV,
        )
    )

    for exported in [monthly_file, balances_file, occurrences_file]:
        text = exported.content.decode("utf-8-sig")
        assert "Bruno Lima" in text
        assert "Ana Souza" not in text
        assert "Dora Melo" not in text
    assert {event.actor_id for event in scenario.audit.events} == {MANAGER_B.id}
    assert len(scenario.audit.events) == 3
