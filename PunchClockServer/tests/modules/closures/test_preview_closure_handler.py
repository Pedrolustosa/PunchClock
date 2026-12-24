from datetime import date

from punch_clock.modules.adjustments.domain.adjustment_kind import AdjustmentKind
from punch_clock.modules.closures.application.commands.close_month_command import (
    CloseMonthCommand,
)
from punch_clock.modules.closures.application.queries.preview_closure_query import (
    PreviewClosureQuery,
)
from punch_clock.modules.punches.domain.punch_type import PunchType
from tests.modules.adjustments.helpers import make_request
from tests.modules.closures.helpers import (
    ADMIN,
    ANA,
    DORA,
    NOW,
    ClosureScenario,
    ana_november,
)
from tests.modules.timesheets.helpers import local_punch


def scenario_with_two() -> ClosureScenario:
    return ClosureScenario(
        users=[ADMIN, ANA, DORA],
        punches=ana_november()
        + [
            local_punch(DORA.id, date(2026, 11, 9), PunchType.ENTRY, 8),
            local_punch(DORA.id, date(2026, 11, 10), PunchType.ENTRY, 8),
        ],
    )


async def test_preview_writes_nothing() -> None:
    scenario = scenario_with_two()

    result = await scenario.preview_handler().handle(PreviewClosureQuery(month="2026-11"))

    assert result.can_close is True
    assert result.blockers == []
    assert scenario.closures.closures == {}
    assert scenario.unit_of_work.commits == 0


async def test_preview_reports_pending_adjustments() -> None:
    scenario = ClosureScenario(
        punches=ana_november(),
        requests=[
            make_request(
                AdjustmentKind.ADD,
                punch_type=PunchType.EXIT,
                requested_at=NOW,
                user_id=ANA.id,
                work_date=date(2026, 11, 4),
            )
        ],
    )

    result = await scenario.preview_handler().handle(PreviewClosureQuery(month="2026-11"))

    assert result.can_close is False
    assert [(blocker.code, blocker.count) for blocker in result.blockers] == [
        ("PendingAdjustments", 1)
    ]


async def test_preview_of_current_month_cannot_close() -> None:
    scenario = ClosureScenario(punches=ana_november())

    result = await scenario.preview_handler().handle(PreviewClosureQuery(month="2026-12"))

    assert result.can_close is False
    assert [blocker.code for blocker in result.blockers] == ["MonthNotEnded"]


async def test_preview_of_closed_month_cannot_close() -> None:
    scenario = ClosureScenario(punches=ana_november())
    await scenario.close_handler().handle(CloseMonthCommand(month="2026-11", actor_id=ADMIN.id))

    result = await scenario.preview_handler().handle(PreviewClosureQuery(month="2026-11"))

    assert result.can_close is False
    assert [blocker.code for blocker in result.blockers] == ["AlreadyClosed"]


async def test_preview_sums_incomplete_days_as_warning() -> None:
    scenario = scenario_with_two()

    result = await scenario.preview_handler().handle(PreviewClosureQuery(month="2026-11"))

    assert [(warning.code, warning.count) for warning in result.warnings] == [("IncompleteDays", 3)]


async def test_preview_numbers_equal_real_close() -> None:
    scenario = scenario_with_two()

    preview = await scenario.preview_handler().handle(PreviewClosureQuery(month="2026-11"))
    closed = await scenario.close_handler().handle(
        CloseMonthCommand(month="2026-11", actor_id=ADMIN.id)
    )

    assert preview.employees == closed.employees
    assert preview.totals.expected_seconds == sum(e.expected_seconds for e in closed.employees)
    assert preview.totals.worked_seconds == sum(e.worked_seconds for e in closed.employees)
    assert preview.totals.balance_seconds == sum(e.balance_seconds for e in closed.employees)
