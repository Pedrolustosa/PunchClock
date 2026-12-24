from datetime import date

import pytest

from punch_clock.modules.closures.application.commands.close_month_command import (
    CloseMonthCommand,
)
from punch_clock.modules.closures.application.commands.reopen_month_command import (
    ReopenMonthCommand,
)
from punch_clock.modules.closures.application.queries.get_closure_query import GetClosureQuery
from punch_clock.modules.closures.application.queries.list_closures_query import (
    ListClosuresQuery,
)
from punch_clock.modules.closures.domain.exceptions import ClosureNotFoundError
from tests.modules.closures.helpers import ADMIN, ANA, ClosureScenario, ana_november
from tests.modules.timesheets.helpers import full_day


def close(month: str) -> CloseMonthCommand:
    return CloseMonthCommand(month=month, actor_id=ADMIN.id)


def scenario() -> ClosureScenario:
    return ClosureScenario(punches=full_day(ANA.id, date(2026, 10, 5)) + ana_november())


async def test_reopen_removes_closure_and_snapshots() -> None:
    current = scenario()
    await current.close_handler().handle(close("2026-11"))

    await current.reopen_handler().handle(ReopenMonthCommand(month="2026-11"))

    assert current.closures.closures == {}
    assert current.closures.snapshots == {}
    assert current.unit_of_work.commits == 2


async def test_reopen_unknown_month_is_not_found() -> None:
    current = scenario()

    with pytest.raises(ClosureNotFoundError):
        await current.reopen_handler().handle(ReopenMonthCommand(month="2026-11"))

    assert current.unit_of_work.commits == 0


async def test_month_can_be_closed_again_after_reopen() -> None:
    current = scenario()
    await current.close_handler().handle(close("2026-11"))
    await current.reopen_handler().handle(ReopenMonthCommand(month="2026-11"))

    result = await current.close_handler().handle(close("2026-11"))

    assert result.closure.month == "2026-11"


async def test_reopen_keeps_other_closed_months() -> None:
    current = scenario()
    await current.close_handler().handle(close("2026-10"))
    await current.close_handler().handle(close("2026-11"))
    october = current.closures.closures["2026-10"]

    await current.reopen_handler().handle(ReopenMonthCommand(month="2026-11"))

    assert list(current.closures.closures) == ["2026-10"]
    assert len(current.closures.snapshots[october.id]) == 1


async def test_get_returns_closure_with_employees() -> None:
    current = scenario()
    await current.close_handler().handle(close("2026-11"))

    result = await current.get_handler().handle(GetClosureQuery(month="2026-11"))

    assert result.closure.closed_by_name == "Administrator"
    assert result.closure.employee_count == 1
    assert [employee.user.full_name for employee in result.employees] == ["Ana Souza"]


async def test_get_unknown_month_is_not_found() -> None:
    with pytest.raises(ClosureNotFoundError):
        await scenario().get_handler().handle(GetClosureQuery(month="2026-11"))


async def test_list_orders_newest_first_with_counts() -> None:
    current = scenario()
    await current.close_handler().handle(close("2026-10"))
    await current.close_handler().handle(close("2026-11"))

    result = await current.list_handler().handle(ListClosuresQuery())

    assert [item.month for item in result.items] == ["2026-11", "2026-10"]
    assert [item.employee_count for item in result.items] == [1, 1]
    assert {item.closed_by_name for item in result.items} == {"Administrator"}
