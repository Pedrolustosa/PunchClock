from punch_clock.modules.reports.application.handlers.report_filters_handler import (
    ReportFiltersHandler,
)
from punch_clock.modules.reports.application.queries.report_filters_query import (
    ReportFiltersQuery,
)
from tests.fakes import FakeTeamAccess, InMemoryUserRepository, admin_actor
from tests.modules.reports.helpers import ADMIN, ANA, BRUNO, CAIO, DORA, EVA, employee


async def test_lists_distinct_non_empty_departments_sorted_ignoring_case() -> None:
    extra = employee("Fabio", "fabio@empresa.dev", "administrativo", "F-6")
    empty = employee("Gil", "gil@empresa.dev", None, "G-7")
    users = InMemoryUserRepository([ADMIN, ANA, BRUNO, CAIO, DORA, EVA, extra, empty])

    result = await ReportFiltersHandler(users, FakeTeamAccess(users)).handle(
        ReportFiltersQuery(actor=admin_actor())
    )

    assert result.departments == ["administrativo", "Financeiro", "RH", "TI", "ti"]
