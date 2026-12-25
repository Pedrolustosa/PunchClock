from datetime import date
from uuid import UUID

import pytest

from punch_clock.modules.adjustments.domain.adjustment_kind import AdjustmentKind
from punch_clock.modules.adjustments.domain.adjustment_request import AdjustmentRequest
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.reports.application.employee_filter import EmployeeFilter
from punch_clock.modules.reports.application.queries.monthly_summary_query import (
    MonthlySummaryQuery,
)
from punch_clock.modules.reports.application.queries.occurrences_query import (
    OccurrencesQuery,
)
from punch_clock.modules.reports.domain.occurrences import OccurrenceType
from punch_clock.modules.team_dashboard.application.queries.get_team_summary_query import (
    GetTeamSummaryQuery,
)
from punch_clock.shared.team_access import Actor
from tests.fakes import actor_of, admin_actor
from tests.modules.adjustments.helpers import make_request
from tests.modules.team_dashboard.helpers import TODAY, DashboardScenario, local_now, manager
from tests.modules.team_dashboard.scenario_data import (
    ABSENCES,
    ANA,
    BRUNO,
    CARLA,
    EVERYONE,
    GESTORA,
    HOLIDAYS,
    history,
)
from tests.modules.timesheets.helpers import full_day

NOW = local_now(TODAY, 15, 0)


def pending_add(
    user_id: UUID, status: AdjustmentStatus = AdjustmentStatus.PENDING
) -> AdjustmentRequest:
    return make_request(
        AdjustmentKind.ADD,
        punch_type=PunchType.EXIT,
        requested_at=local_now(date(2026, 12, 8), 17),
        user_id=user_id,
        work_date=date(2026, 12, 8),
        status=status,
    )


def scenario(**changes) -> DashboardScenario:
    options = {"punches": history(), "absences": ABSENCES, "holidays": HOLIDAYS, **changes}
    return DashboardScenario(EVERYONE, options.pop("now", NOW), **options)


ACTORS = [
    pytest.param(admin_actor(), None, id="admin"),
    pytest.param(actor_of(GESTORA), None, id="manager"),
    pytest.param(admin_actor(), "rh", id="department"),
]


@pytest.mark.parametrize(("actor", "department"), ACTORS)
async def test_month_to_date_matches_the_monthly_summary(
    actor: Actor, department: str | None
) -> None:
    target = scenario()

    summary = await target.summary().handle(GetTeamSummaryQuery(department, actor=actor))
    report = await target.monthly().handle(
        MonthlySummaryQuery("2026-12", filters=EmployeeFilter(department=department), actor=actor)
    )

    assert summary.month == "2026-12"
    assert summary.month_to_date.expected_seconds == report.totals.expected_seconds
    assert summary.month_to_date.worked_seconds == report.totals.worked_seconds
    assert summary.month_to_date.balance_seconds == report.totals.balance_seconds
    assert report.totals.expected_seconds > 0


@pytest.mark.parametrize(("actor", "department"), ACTORS)
async def test_occurrence_counts_match_the_occurrences_report(
    actor: Actor, department: str | None
) -> None:
    target = scenario()

    summary = await target.summary().handle(GetTeamSummaryQuery(department, actor=actor))
    report = await target.occurrences().handle(
        OccurrencesQuery(
            date(2026, 12, 1), TODAY, filters=EmployeeFilter(department=department), actor=actor
        )
    )

    counts = summary.month_to_date.occurrences
    assert counts.unjustified_absence == report.summary[OccurrenceType.UNJUSTIFIED_ABSENCE]
    assert counts.late == report.summary[OccurrenceType.LATE]
    assert counts.early_leave == report.summary[OccurrenceType.EARLY_LEAVE]
    assert counts.incomplete_day == report.summary[OccurrenceType.INCOMPLETE_DAY]


async def test_known_month_occurrences_for_the_team() -> None:
    summary = await scenario().summary().handle(GetTeamSummaryQuery(actor=actor_of(GESTORA)))

    counts = summary.month_to_date.occurrences
    assert counts.unjustified_absence == 3
    assert counts.incomplete_day == 1
    assert counts.late == 1
    assert counts.early_leave == 1


async def test_incomplete_days_cover_the_seven_days_ending_yesterday() -> None:
    target = scenario()

    summary = await target.summary().handle(GetTeamSummaryQuery(actor=admin_actor()))
    report = await target.occurrences().handle(
        OccurrencesQuery(
            date(2026, 12, 10),
            date(2026, 12, 16),
            types=(OccurrenceType.INCOMPLETE_DAY,),
            actor=admin_actor(),
        )
    )

    assert summary.incomplete_days_last7 == 1 == report.total_items
    assert summary.month_to_date.occurrences.incomplete_day == 3


async def test_pending_adjustments_respect_the_scope() -> None:
    requests = [
        pending_add(ANA.id),
        pending_add(BRUNO.id),
        pending_add(CARLA.id),
        pending_add(ANA.id, AdjustmentStatus.APPROVED),
    ]
    target = scenario(adjustments=requests)

    manager_summary = await target.summary().handle(GetTeamSummaryQuery(actor=actor_of(GESTORA)))
    admin_summary = await target.summary().handle(GetTeamSummaryQuery(actor=admin_actor()))

    assert manager_summary.pending_adjustments == 2
    assert admin_summary.pending_adjustments == 3


async def test_manager_without_reports_gets_zeros() -> None:
    lonely = manager("Gestor Sozinho")
    target = DashboardScenario([*EVERYONE, lonely], NOW, punches=history())

    summary = await target.summary().handle(GetTeamSummaryQuery(actor=actor_of(lonely)))

    assert summary.month_to_date.expected_seconds == 0
    assert summary.month_to_date.worked_seconds == 0
    assert summary.month_to_date.balance_seconds == 0
    assert summary.month_to_date.occurrences.unjustified_absence == 0
    assert summary.pending_adjustments == 0
    assert summary.incomplete_days_last7 == 0
    assert summary.trend == []


async def test_trend_has_the_fourteen_days_ending_yesterday_without_weekends() -> None:
    summary = await scenario().summary().handle(GetTeamSummaryQuery(actor=actor_of(GESTORA)))

    dates = [item.date for item in summary.trend]
    assert dates == [
        date(2026, 12, 3),
        date(2026, 12, 4),
        date(2026, 12, 7),
        date(2026, 12, 8),
        date(2026, 12, 9),
        date(2026, 12, 10),
        date(2026, 12, 11),
        date(2026, 12, 14),
        date(2026, 12, 15),
        date(2026, 12, 16),
    ]
    by_date = {item.date: item for item in summary.trend}
    assert (by_date[date(2026, 12, 3)].present, by_date[date(2026, 12, 3)].absent) == (1, 1)
    assert by_date[date(2026, 12, 7)].excused == 1
    assert by_date[date(2026, 12, 7)].present == 1
    assert by_date[date(2026, 12, 8)].present == 2
    assert (by_date[date(2026, 12, 10)].present, by_date[date(2026, 12, 10)].absent) == (1, 1)
    assert by_date[date(2026, 12, 11)].excused == 2
    assert by_date[date(2026, 12, 11)].present == 0
    assert by_date[date(2026, 12, 16)].weekday == "Wednesday"


async def test_first_day_of_month_uses_only_today_and_the_previous_month_for_the_trend() -> None:
    first = date(2027, 1, 1)
    punches = [*history(), *full_day(ANA.id, date(2026, 12, 28))]
    target = DashboardScenario(EVERYONE, local_now(first, 18), punches=punches)

    summary = await target.summary().handle(GetTeamSummaryQuery(actor=actor_of(GESTORA)))
    report = await target.monthly().handle(MonthlySummaryQuery("2027-01", actor=actor_of(GESTORA)))

    assert summary.month == "2027-01"
    assert summary.month_to_date.expected_seconds == report.totals.expected_seconds
    assert summary.month_to_date.worked_seconds == 0
    assert summary.trend[0].date == date(2026, 12, 18)
    assert summary.trend[-1].date == date(2026, 12, 31)
    assert date(2026, 12, 28) in {item.date for item in summary.trend}
