from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from punch_clock.modules.inconsistencies.application.handlers.list_findings_handler import (
    ListFindingsHandler,
)
from punch_clock.modules.inconsistencies.application.queries.list_findings_query import (
    ListFindingsQuery,
)
from punch_clock.modules.inconsistencies.application.requests.list_findings_params import (
    ListFindingsParams,
)
from punch_clock.modules.inconsistencies.domain.exceptions import InvalidFindingPeriodError
from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode
from punch_clock.modules.inconsistencies.domain.severity import Severity
from punch_clock.modules.reports.domain.exceptions import ReportTooLargeError
from punch_clock.shared.exceptions import UnprocessableError
from punch_clock.shared.team_access import NotInTeamError
from tests.fakes import actor_of, make_user
from tests.modules.inconsistencies.helpers import (
    TODAY,
    YESTERDAY,
    make_day,
    make_dismissal,
    make_world,
    night,
)


def handler(world, enabled: bool = False) -> ListFindingsHandler:
    return ListFindingsHandler(world.service, enabled)


async def run(world, actor, enabled: bool = False, **filters):
    return await handler(world, enabled).handle(ListFindingsQuery(actor=actor, **filters))


class TestAccess:
    async def test_admin_sees_everyone(self) -> None:
        world = make_world()
        world.reader.days = [
            night(world.ana.id, YESTERDAY),
            night(world.beto.id, YESTERDAY),
            night(world.davi.id, YESTERDAY),
        ]

        result = await run(world, actor_of(world.admin))

        assert {item.employee_name for item in result.items} == {
            "Ana Lima",
            "Beto Reis",
            "Davi Souza",
        }

    async def test_manager_sees_only_the_direct_team(self) -> None:
        world = make_world()
        world.reader.days = [night(world.ana.id, YESTERDAY), night(world.beto.id, YESTERDAY)]

        result = await run(world, actor_of(world.manager))

        assert [item.employee_name for item in result.items] == ["Ana Lima"]
        assert world.reader.reads[0][0] == frozenset({world.ana.id})

    async def test_manager_filtering_an_outsider_is_forbidden(self) -> None:
        world = make_world()

        with pytest.raises(NotInTeamError):
            await run(world, actor_of(world.manager), user_id=world.beto.id)

        assert world.reader.reads == []

    async def test_more_than_500_employees_is_rejected(self) -> None:
        extra = [make_user(email=f"u{index}@punchclock.dev") for index in range(500)]
        world = make_world(extra=extra)

        with pytest.raises(ReportTooLargeError) as error:
            await run(world, actor_of(world.admin))

        assert "500" in error.value.message
        assert world.reader.reads == []

    async def test_inactive_employee_with_punches_is_analyzed(self) -> None:
        inactive = make_user(email="ivo@punchclock.dev", full_name="Ivo", is_active=False)
        world = make_world(extra=[inactive])
        world.reader.days = [night(inactive.id, YESTERDAY)]

        result = await run(world, actor_of(world.admin))

        assert [item.employee_name for item in result.items] == ["Ivo"]


class TestPeriod:
    async def test_default_is_seven_days_ending_yesterday(self) -> None:
        world = make_world()

        result = await run(world, actor_of(world.admin))

        assert (result.date_from, result.date_to) == (date(2026, 12, 18), YESTERDAY)
        assert world.reader.reads[0][1:] == (date(2026, 12, 18), YESTERDAY)

    async def test_only_from_extends_seven_days_capped_at_today(self) -> None:
        world = make_world()

        result = await run(world, actor_of(world.admin), date_from=date(2026, 12, 22))

        assert (result.date_from, result.date_to) == (date(2026, 12, 22), TODAY)

    async def test_only_to_goes_back_seven_days(self) -> None:
        world = make_world()

        result = await run(world, actor_of(world.admin), date_to=date(2026, 12, 10))

        assert result.date_from == date(2026, 12, 4)

    async def test_today_is_allowed(self) -> None:
        world = make_world()
        world.reader.days = [night(world.ana.id, TODAY, "01:00")]

        result = await run(world, actor_of(world.admin), date_from=TODAY, date_to=TODAY)

        assert len(result.items) == 1

    @pytest.mark.parametrize(
        ("date_from", "date_to"),
        [
            (date(2026, 12, 20), date(2026, 12, 19)),
            (date(2026, 11, 1), date(2026, 12, 2)),
            (date(2026, 12, 20), date(2026, 12, 26)),
        ],
    )
    async def test_invalid_periods_are_unprocessable(self, date_from, date_to) -> None:
        world = make_world()

        with pytest.raises(InvalidFindingPeriodError) as error:
            await run(world, actor_of(world.admin), date_from=date_from, date_to=date_to)

        assert isinstance(error.value, UnprocessableError)

    async def test_thirty_one_days_are_accepted(self) -> None:
        world = make_world()

        result = await run(
            world, actor_of(world.admin), date_from=date(2026, 11, 24), date_to=YESTERDAY
        )

        assert result.date_from == date(2026, 11, 24)

    @pytest.mark.parametrize(
        "params",
        [
            {"from": "2026-12-20", "to": "2026-12-19"},
            {"from": "2026-11-01", "to": "2026-12-02"},
            {"from": "20-12-2026"},
            {"page": 0},
            {"pageSize": 101},
        ],
    )
    def test_params_reject_invalid_values(self, params) -> None:
        with pytest.raises(ValidationError):
            ListFindingsParams.model_validate(params)

    def test_params_defaults(self) -> None:
        params = ListFindingsParams.model_validate({})

        assert (params.page, params.page_size, params.include_dismissed) == (1, 50, False)

    async def test_only_days_inside_the_period_are_listed(self) -> None:
        world = make_world()
        world.reader.days = [
            night(world.ana.id, date(2026, 12, 17)),
            night(world.ana.id, date(2026, 12, 18)),
        ]

        result = await run(world, actor_of(world.admin))

        assert [item.work_date for item in result.items] == [date(2026, 12, 18)]


class TestFiltersAndOrder:
    def scenario(self):
        world = make_world()
        world.reader.days = [
            make_day(world.ana.id, YESTERDAY, ("07:00", "12:00", "13:00", "20:01")),
            night(world.beto.id, YESTERDAY),
            make_day(world.davi.id, YESTERDAY, ("08:00", "08:01")),
            night(world.ana.id, date(2026, 12, 23)),
        ]
        return world

    async def test_order_is_date_desc_severity_name_code(self) -> None:
        world = self.scenario()

        result = await run(world, actor_of(world.admin))

        assert [(item.work_date, item.employee_name, item.code) for item in result.items] == [
            (YESTERDAY, "Ana Lima", InconsistencyCode.LONG_DAY),
            (YESTERDAY, "Beto Reis", InconsistencyCode.UNUSUAL_HOUR),
            (YESTERDAY, "Davi Souza", InconsistencyCode.QUICK_SUCCESSION),
            (date(2026, 12, 23), "Ana Lima", InconsistencyCode.UNUSUAL_HOUR),
        ]

    async def test_same_severity_sorts_by_name_then_code(self) -> None:
        world = make_world()
        world.reader.days = [
            make_day(world.davi.id, YESTERDAY, ("23:00", "23:30", "23:40", "23:50")),
            night(world.ana.id, YESTERDAY),
        ]

        result = await run(world, actor_of(world.admin), severity=Severity.MEDIUM)

        assert [(item.employee_name, item.code) for item in result.items] == [
            ("Ana Lima", InconsistencyCode.UNUSUAL_HOUR),
            ("Davi Souza", InconsistencyCode.LUNCH_OUT_OF_RANGE),
            ("Davi Souza", InconsistencyCode.UNUSUAL_HOUR),
        ]

    async def test_filter_by_severity_code_user_and_department(self) -> None:
        world = self.scenario()
        admin = actor_of(world.admin)

        by_severity = await run(world, admin, severity=Severity.LOW)
        by_code = await run(world, admin, code=InconsistencyCode.UNUSUAL_HOUR)
        by_user = await run(world, admin, user_id=world.ana.id)
        by_department = await run(world, admin, department="vendas")
        mismatch = await run(world, admin, user_id=world.beto.id, department="Vendas")

        assert [item.code for item in by_severity.items] == [InconsistencyCode.QUICK_SUCCESSION]
        assert {item.employee_name for item in by_code.items} == {"Ana Lima", "Beto Reis"}
        assert {item.employee_name for item in by_user.items} == {"Ana Lima"}
        assert {item.employee_name for item in by_department.items} == {"Ana Lima", "Davi Souza"}
        assert mismatch.items == []

    async def test_pagination_and_summary_before_paging(self) -> None:
        world = self.scenario()

        result = await run(world, actor_of(world.admin), page=2, page_size=3)

        assert len(result.items) == 1
        assert (result.total_items, result.total_pages, result.page) == (4, 2, 2)
        assert result.summary.total == 4
        assert result.summary.by_severity == {"High": 1, "Medium": 2, "Low": 1}
        assert result.summary.by_code["UnusualHour"] == 2
        assert result.summary.by_code["IdenticalTimes"] == 0
        assert len(result.summary.by_code) == 7

    async def test_summary_follows_filters(self) -> None:
        world = self.scenario()

        result = await run(world, actor_of(world.admin), severity=Severity.MEDIUM)

        assert result.summary.total == 2
        assert result.summary.by_severity == {"High": 0, "Medium": 2, "Low": 0}

    async def test_empty_result(self) -> None:
        world = make_world()

        result = await run(world, actor_of(world.admin))

        assert result.items == []
        assert (result.total_items, result.total_pages) == (0, 0)

    async def test_explainer_flag_is_exposed(self) -> None:
        world = make_world()

        assert (await run(world, actor_of(world.admin), enabled=True)).explainer_enabled
        assert not (await run(world, actor_of(world.admin))).explainer_enabled


class TestDismissed:
    async def test_dismissed_are_hidden_and_not_counted_by_default(self) -> None:
        world = make_world()
        world.reader.days = [night(world.ana.id, YESTERDAY), night(world.beto.id, YESTERDAY)]
        await world.dismissals.add(
            make_dismissal(world.ana.id, YESTERDAY, InconsistencyCode.UNUSUAL_HOUR, "Plantão")
        )

        result = await run(world, actor_of(world.admin))

        assert [item.employee_name for item in result.items] == ["Beto Reis"]
        assert result.summary.total == 1

    async def test_include_dismissed_shows_details(self) -> None:
        world = make_world()
        world.reader.days = [night(world.ana.id, YESTERDAY)]
        await world.dismissals.add(
            make_dismissal(world.ana.id, YESTERDAY, InconsistencyCode.UNUSUAL_HOUR, "Plantão")
        )

        result = await run(world, actor_of(world.admin), include_dismissed=True)

        [item] = result.items
        assert item.dismissed
        assert (item.dismissed_by_name, item.note) == ("Alice Admin", "Plantão")
        assert item.dismissed_at is not None
        assert result.summary.total == 1

    async def test_dismissal_of_a_vanished_finding_is_ignored(self) -> None:
        world = make_world()
        await world.dismissals.add(
            make_dismissal(world.ana.id, YESTERDAY, InconsistencyCode.UNUSUAL_HOUR)
        )

        result = await run(world, actor_of(world.admin), include_dismissed=True)

        assert result.items == []


async def test_finding_dto_carries_employee_and_facts() -> None:
    world = make_world()
    world.reader.days = [night(world.ana.id, YESTERDAY, "23:15")]

    [item] = (await run(world, actor_of(world.admin))).items

    assert item.user_id == world.ana.id
    assert item.department == "Vendas"
    assert item.facts == {"times": "23:15"}
    assert item.severity == Severity.MEDIUM
    assert not item.dismissed


async def test_reads_once_for_the_whole_listing() -> None:
    world = make_world()

    await run(world, actor_of(world.admin), date_to=YESTERDAY - timedelta(days=1))

    assert len(world.reader.reads) == 1
