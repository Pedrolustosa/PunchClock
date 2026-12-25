from datetime import date, timedelta

import pytest

from punch_clock.modules.reports.application.employee_filter import EmployeeFilter
from punch_clock.modules.reports.application.queries.occurrences_query import (
    OccurrencesQuery,
)
from punch_clock.modules.reports.domain.exceptions import InvalidReportPeriodError
from punch_clock.modules.reports.domain.occurrences import OccurrenceType
from punch_clock.modules.users.domain.employee_status import EmployeeStatus
from tests.fakes import admin_actor
from tests.modules.reports.helpers import ANA, BRUNO, TODAY, ReportScenario
from tests.modules.timesheets.helpers import full_day

NOVEMBER = (date(2026, 11, 1), date(2026, 11, 30))


async def occurrences(scenario: ReportScenario, date_from: date, date_to: date, **changes):
    return await scenario.occurrences().handle(
        OccurrencesQuery(date_from=date_from, date_to=date_to, **changes, actor=admin_actor())
    )


async def test_finds_absence_late_early_leave_and_incomplete_day() -> None:
    result = await occurrences(ReportScenario(), *NOVEMBER, page_size=100)

    found = {
        (item.date, item.employee.full_name, item.type, item.value_seconds) for item in result.items
    }
    assert (date(2026, 11, 10), "Ana Souza", OccurrenceType.UNJUSTIFIED_ABSENCE, 8 * 3600) in found
    assert (date(2026, 11, 3), "Bruno Lima", OccurrenceType.LATE, 40 * 60) in found
    assert (date(2026, 11, 3), "Bruno Lima", OccurrenceType.EARLY_LEAVE, 3600) in found
    assert (date(2026, 11, 4), "Bruno Lima", OccurrenceType.INCOMPLETE_DAY, None) in found
    assert result.date_from == NOVEMBER[0]
    assert result.date_to == NOVEMBER[1]


async def test_orders_by_date_desc_then_name() -> None:
    result = await occurrences(ReportScenario(), *NOVEMBER, page_size=100)

    keys = [(item.date, item.employee.full_name.casefold()) for item in result.items]
    assert keys == sorted(keys, key=lambda key: (-key[0].toordinal(), key[1]))
    assert result.items[0].weekday == result.items[0].date.strftime("%A")


async def test_exactly_93_days_is_allowed() -> None:
    result = await occurrences(ReportScenario(), TODAY - timedelta(days=92), TODAY)

    assert result.total_items > 0


@pytest.mark.parametrize(
    ("date_from", "date_to"),
    [
        (TODAY - timedelta(days=93), TODAY),
        (TODAY, TODAY + timedelta(days=1)),
        (date(2026, 11, 10), date(2026, 11, 9)),
    ],
)
async def test_invalid_periods_are_rejected(date_from: date, date_to: date) -> None:
    with pytest.raises(InvalidReportPeriodError):
        await occurrences(ReportScenario(), date_from, date_to)


async def test_period_across_two_months_builds_both_timesheets() -> None:
    scenario = ReportScenario()

    result = await occurrences(
        scenario, date(2026, 11, 25), date(2026, 12, 4), filters=EmployeeFilter(search="ana")
    )

    months = {
        (start.month, end.month)
        for user_id, start, end in scenario.punches.period_queries
        if user_id == ANA.id
    }
    assert months == {(11, 11), (12, 12)}
    assert {item.date.month for item in result.items} == {12}
    assert all(date(2026, 11, 25) <= item.date <= date(2026, 12, 4) for item in result.items)


@pytest.mark.parametrize(
    ("types", "expected"),
    [
        ((OccurrenceType.LATE,), {OccurrenceType.LATE}),
        (
            (OccurrenceType.LATE, OccurrenceType.INCOMPLETE_DAY),
            {OccurrenceType.LATE, OccurrenceType.INCOMPLETE_DAY},
        ),
        ((), set(OccurrenceType)),
    ],
)
async def test_filters_by_types(
    types: tuple[OccurrenceType, ...], expected: set[OccurrenceType]
) -> None:
    result = await occurrences(ReportScenario(), *NOVEMBER, types=types, page_size=100)

    assert {item.type for item in result.items} == expected


async def test_paginates_and_counts_before_pagination() -> None:
    scenario = ReportScenario(punches=full_day(ANA.id, date(2026, 11, 2)))
    period = (date(2026, 11, 1), date(2026, 12, 7))

    pages = [await occurrences(scenario, *period, page=page, page_size=10) for page in (1, 2, 3)]

    assert [len(page.items) for page in pages] == [10, 10, 5]
    assert {(page.total_items, page.total_pages) for page in pages} == {(25, 3)}
    assert pages[2].summary == {
        OccurrenceType.UNJUSTIFIED_ABSENCE: 25,
        OccurrenceType.LATE: 0,
        OccurrenceType.EARLY_LEAVE: 0,
        OccurrenceType.INCOMPLETE_DAY: 0,
    }


async def test_summary_respects_type_and_employee_filters() -> None:
    result = await occurrences(
        ReportScenario(),
        *NOVEMBER,
        types=(OccurrenceType.LATE,),
        filters=EmployeeFilter(status=EmployeeStatus.ACTIVE, department="rh"),
    )

    assert {item.employee.id for item in result.items} == {BRUNO.id}
    assert result.summary[OccurrenceType.LATE] == 1
    assert result.summary[OccurrenceType.INCOMPLETE_DAY] == 0
