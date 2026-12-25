from dataclasses import replace
from datetime import date, time, timedelta

import pytest

from punch_clock.modules.absences.domain.absence_kind import AbsenceKind
from punch_clock.modules.punches.application.day_summary import summarize_day
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.reports.domain.exceptions import ReportTooLargeError
from punch_clock.modules.schedules.domain.default_schedule import default_schedule
from punch_clock.modules.team_dashboard.application.queries.get_team_today_query import (
    GetTeamTodayQuery,
)
from punch_clock.modules.team_dashboard.domain.today_status import TodayStatus
from tests.fakes import actor_of, admin_actor
from tests.modules.absences.helpers import make_absence
from tests.modules.holidays.helpers import make_holiday
from tests.modules.team_dashboard.helpers import TODAY, DashboardScenario, local_now, person
from tests.modules.team_dashboard.scenario_data import (
    ADMIN,
    ANA,
    BRUNO,
    CARLA,
    DAVI,
    ELISA,
    EVERYONE,
    GESTORA,
    history,
)
from tests.modules.timesheets.helpers import local_punch

NOON = local_now(TODAY, 12, 30)


def scenario(**changes) -> DashboardScenario:
    options = {"punches": history(), **changes}
    return DashboardScenario(EVERYONE, options.pop("now", NOON), **options)


async def test_admin_sees_every_active_employee_ordered_by_status() -> None:
    response = await scenario().today().handle(GetTeamTodayQuery(actor=actor_of(ADMIN)))

    assert [(item.full_name, item.status) for item in response.items] == [
        ("Administrador", TodayStatus.LATE),
        ("Bruno Lima", TodayStatus.LATE),
        ("Carla Dias", TodayStatus.LATE),
        ("Davi Melo", TodayStatus.LATE),
        ("Gestora Alves", TodayStatus.LATE),
        ("Ana Souza", TodayStatus.ON_LUNCH),
    ]
    assert ELISA.id not in {item.user_id for item in response.items}
    assert response.date == TODAY
    assert response.server_time == NOON
    assert response.counts.total == 6
    assert response.counts.late == 5
    assert response.counts.on_lunch == 1
    assert response.counts.expected_today == 6


async def test_manager_sees_only_active_direct_reports() -> None:
    response = await scenario().today().handle(GetTeamTodayQuery(actor=actor_of(GESTORA)))

    assert {item.user_id for item in response.items} == {ANA.id, BRUNO.id}


async def test_user_who_never_punched_appears() -> None:
    novato = person("Novato Silva", "TI")
    handler = DashboardScenario([novato], local_now(TODAY, 8, 5)).today()

    response = await handler.handle(GetTeamTodayQuery(actor=admin_actor()))

    assert [(item.user_id, item.status) for item in response.items] == [
        (novato.id, TodayStatus.NOT_STARTED)
    ]
    assert response.items[0].expected_start == "08:00"
    assert response.items[0].worked_seconds == 0
    assert response.items[0].first_entry_at is None


async def test_department_filter_ignores_case() -> None:
    response = (
        await scenario().today().handle(GetTeamTodayQuery(department="ti", actor=admin_actor()))
    )

    assert [item.user_id for item in response.items] == [ANA.id]


async def test_more_than_500_employees_is_rejected() -> None:
    users = [person(f"Pessoa {index:03d}") for index in range(501)]
    handler = DashboardScenario(users, NOON).today()

    with pytest.raises(ReportTooLargeError):
        await handler.handle(GetTeamTodayQuery(actor=admin_actor()))


@pytest.mark.parametrize("is_manager", [False, True])
async def test_queries_are_batched(is_manager: bool) -> None:
    boss = GESTORA
    users = [boss] + [
        replace(person(f"Pessoa {index:02d}", "TI"), manager_id=boss.id) for index in range(50)
    ]
    punches = [local_punch(user.id, TODAY, PunchType.ENTRY, 8) for user in users[1:20]]
    target = DashboardScenario(
        users,
        NOON,
        punches=punches,
        schedules=[replace(default_schedule(users[3].id), updated_at=NOON)],
        absences=[make_absence(users[30].id, TODAY)],
        holidays=[make_holiday(TODAY + timedelta(days=1))],
    )
    actor = actor_of(boss) if is_manager else admin_actor()

    response = await target.today(counted=True).handle(GetTeamTodayQuery(actor=actor))

    assert response.counts.total == (50 if is_manager else 51)
    assert len(target.calls) <= 6


async def test_punch_times_and_worked_seconds_come_from_the_day_summary() -> None:
    target = scenario(now=local_now(TODAY, 15, 0))
    punches = await target.punches.list_by_user_and_date(ANA.id, TODAY)

    response = await target.today().handle(GetTeamTodayQuery(actor=actor_of(GESTORA)))

    ana = next(item for item in response.items if item.user_id == ANA.id)
    expected = summarize_day(punches, local_now(TODAY, 15, 0))
    assert ana.first_entry_at == punches[0].punched_at
    assert ana.last_punch_at == punches[-1].punched_at
    assert ana.worked_seconds == int(expected.worked.total_seconds()) == 3 * 3600 + 55 * 60
    assert ana.status == TodayStatus.ON_LUNCH


async def test_absence_holiday_and_saved_schedule_are_used() -> None:
    late_start = replace(
        default_schedule(BRUNO.id), start_time=time(13, 0), end_time=time(22, 0), updated_at=NOON
    )
    target = scenario(
        absences=[make_absence(DAVI.id, TODAY, kind=AbsenceKind.MEDICAL_CERTIFICATE)],
        schedules=[late_start],
    )

    response = await target.today().handle(GetTeamTodayQuery(actor=admin_actor()))

    by_id = {item.user_id: item for item in response.items}
    assert by_id[DAVI.id].status == TodayStatus.ABSENT
    assert by_id[DAVI.id].absence_kind == "MedicalCertificate"
    assert by_id[DAVI.id].expected_start is None
    assert by_id[BRUNO.id].status == TodayStatus.NOT_STARTED
    assert by_id[BRUNO.id].expected_start == "13:00"
    assert by_id[CARLA.id].status == TodayStatus.LATE


async def test_holiday_today_keeps_the_real_status_of_who_punched() -> None:
    target = scenario(holidays=[make_holiday(TODAY)])

    response = await target.today().handle(GetTeamTodayQuery(actor=admin_actor()))

    by_id = {item.user_id: item.status for item in response.items}
    assert by_id[ANA.id] == TodayStatus.ON_LUNCH
    assert by_id[BRUNO.id] == TodayStatus.HOLIDAY
    assert response.counts.holiday == 5
    assert response.counts.expected_today == 1


async def test_weekend_shows_day_off() -> None:
    saturday = date(2026, 12, 19)
    target = DashboardScenario(EVERYONE, local_now(saturday, 10), punches=history())

    response = await target.today().handle(GetTeamTodayQuery(actor=actor_of(GESTORA)))

    assert {item.status for item in response.items} == {TodayStatus.DAY_OFF}
    assert response.counts.day_off == 2
    assert response.counts.expected_today == 0
