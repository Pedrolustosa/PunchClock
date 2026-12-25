from uuid import uuid4

import pytest

from punch_clock.modules.reports.application.employee_filter import EmployeeFilter
from punch_clock.modules.reports.application.queries.monthly_summary_query import (
    MonthlySummaryQuery,
)
from punch_clock.modules.reports.domain.exceptions import (
    FutureReportMonthError,
    ReportTooLargeError,
)
from punch_clock.modules.reports.domain.monthly_summary_sort import MonthlySummarySort
from punch_clock.modules.reports.domain.sort_direction import SortDirection
from punch_clock.modules.users.domain.employee_status import EmployeeStatus
from tests.fakes import admin_actor, make_user
from tests.modules.reports.helpers import ANA, BRUNO, CAIO, ReportScenario


def names(response) -> list[str]:
    return [item.employee.full_name for item in response.items]


async def summary(scenario: ReportScenario, month: str = "2026-11", **filters):
    return await scenario.monthly().handle(
        MonthlySummaryQuery(month=month, filters=EmployeeFilter(**filters), actor=admin_actor())
    )


async def test_only_employees_who_started_by_month_end_appear() -> None:
    scenario = ReportScenario()

    result = await summary(scenario)

    assert names(result) == ["Ana Souza", "Bruno Lima", "Caio Reis"]
    assert result.month == "2026-11"
    assert result.is_closed is False
    assert scenario.users.report_queries == 1


async def test_each_row_matches_the_timesheet_totals() -> None:
    scenario = ReportScenario()

    result = await summary(scenario)

    service = scenario.timesheets()
    for item in result.items:
        totals = (await service.build(item.employee.id, "2026-11")).totals
        assert (
            item.expected_seconds,
            item.worked_seconds,
            item.balance_seconds,
            item.overtime_seconds,
            item.deficit_seconds,
            item.late_seconds,
            item.early_leave_seconds,
            item.unjustified_absence_days,
            item.incomplete_days,
            item.days_with_records,
        ) == (
            totals.expected_seconds,
            totals.worked_seconds,
            totals.balance_seconds,
            totals.overtime_seconds,
            totals.deficit_seconds,
            totals.late_seconds,
            totals.early_leave_seconds,
            totals.unjustified_absence_days,
            totals.incomplete_days,
            totals.days_with_records,
        )


async def test_totals_sum_the_rows_and_count_employees() -> None:
    result = await summary(ReportScenario())

    assert result.totals.employee_count == 3
    assert result.totals.worked_seconds == sum(item.worked_seconds for item in result.items)
    assert result.totals.balance_seconds == sum(item.balance_seconds for item in result.items)
    assert result.totals.unjustified_absence_days == sum(
        item.unjustified_absence_days for item in result.items
    )


async def test_bruno_has_late_early_leave_and_incomplete_day() -> None:
    result = await summary(ReportScenario(), search="bruno")

    [row] = result.items
    assert row.late_seconds == 40 * 60
    assert row.early_leave_seconds == 60 * 60
    assert row.incomplete_days == 1
    assert row.employee.department == "RH"
    assert row.employee.registration_number == "B-2"


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (EmployeeStatus.ALL, ["Ana Souza", "Bruno Lima", "Caio Reis"]),
        (EmployeeStatus.ACTIVE, ["Ana Souza", "Bruno Lima"]),
        (EmployeeStatus.INACTIVE, ["Caio Reis"]),
    ],
)
async def test_filters_by_status(status: EmployeeStatus, expected: list[str]) -> None:
    assert names(await summary(ReportScenario(), status=status)) == expected


async def test_filters_by_department_ignoring_case() -> None:
    assert names(await summary(ReportScenario(), department="TI")) == ["Ana Souza", "Caio Reis"]
    assert names(await summary(ReportScenario(), department="rh")) == ["Bruno Lima"]


@pytest.mark.parametrize(
    ("search", "expected"),
    [
        ("souza", ["Ana Souza"]),
        ("CAIO@", ["Caio Reis"]),
        ("b-2", ["Bruno Lima"]),
        ("50%", ["Bruno Lima"]),
        ("%", ["Bruno Lima"]),
        ("_5", ["Bruno Lima"]),
        ("zzz", []),
    ],
)
async def test_filters_by_search(search: str, expected: list[str]) -> None:
    assert names(await summary(ReportScenario(), search=search)) == expected


async def test_future_month_is_rejected() -> None:
    with pytest.raises(FutureReportMonthError):
        await summary(ReportScenario(), month="2027-01")


async def test_current_month_is_allowed() -> None:
    result = await summary(ReportScenario(), month="2026-12")

    assert names(result) == ["Ana Souza", "Bruno Lima", "Caio Reis", "Eva Nunes"]


async def test_more_than_500_employees_is_rejected() -> None:
    crowd = [
        make_user(email=f"p{index}@empresa.dev", full_name=f"P {index}") for index in range(501)
    ]

    with pytest.raises(ReportTooLargeError):
        await summary(ReportScenario(users=crowd, punches=[]))


async def test_exactly_500_employees_is_allowed() -> None:
    crowd = [
        make_user(email=f"p{index}@empresa.dev", full_name=f"P {index}") for index in range(500)
    ]

    result = await summary(ReportScenario(users=crowd, punches=[]))

    assert result.items == []


async def test_closed_month_is_flagged() -> None:
    result = await summary(ReportScenario(closed=("2026-11",)))

    assert result.is_closed is True


async def test_sorts_on_the_server_with_name_tiebreak() -> None:
    scenario = ReportScenario()

    result = await scenario.monthly().handle(
        MonthlySummaryQuery(
            month="2026-11",
            sort_by=MonthlySummarySort.INCOMPLETE,
            direction=SortDirection.DESC,
            actor=admin_actor(),
        )
    )

    assert names(result)[0] == "Bruno Lima"
    assert names(result)[1:] == ["Ana Souza", "Caio Reis"]


async def test_unknown_employees_are_not_queried_individually() -> None:
    scenario = ReportScenario()
    scenario.users.users[uuid4()] = make_user(email="x@empresa.dev", full_name="Xavier")

    result = await summary(scenario)

    assert "Xavier" not in names(result)
    assert scenario.users.report_queries == 1
    assert ANA.id in {item.employee.id for item in result.items}
    assert {BRUNO.id, CAIO.id} <= {item.employee.id for item in result.items}
