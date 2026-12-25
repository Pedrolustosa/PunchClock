from datetime import time
from uuid import uuid4

from punch_clock.modules.team_dashboard.domain.today_counts import TodayCounts
from punch_clock.modules.team_dashboard.domain.today_employee import TodayEmployee
from punch_clock.modules.team_dashboard.domain.today_snapshot import build_today_snapshot
from punch_clock.modules.team_dashboard.domain.today_status import TodayStatus


def row(name: str, status: TodayStatus) -> TodayEmployee:
    return TodayEmployee(
        user_id=uuid4(),
        full_name=name,
        email=f"{name.lower()}@empresa.dev",
        department=None,
        status=status,
        absence_kind=None,
        first_entry_at=None,
        last_punch_at=None,
        worked_seconds=0,
        expected_start=time(8, 0),
    )


def test_orders_by_status_priority_then_name() -> None:
    rows = [
        row("Zeca", TodayStatus.DAY_OFF),
        row("bruno", TodayStatus.WORKING),
        row("Ana", TodayStatus.WORKING),
        row("Caio", TodayStatus.HOLIDAY),
        row("Davi", TodayStatus.ABSENT),
        row("Eva", TodayStatus.FINISHED),
        row("Fabio", TodayStatus.NOT_STARTED),
        row("Gil", TodayStatus.ON_LUNCH),
        row("Hugo", TodayStatus.NO_SHOW),
        row("Iris", TodayStatus.LATE),
    ]

    ordered, _ = build_today_snapshot(rows)

    assert [item.full_name for item in ordered] == [
        "Iris",
        "Hugo",
        "Ana",
        "bruno",
        "Gil",
        "Fabio",
        "Eva",
        "Davi",
        "Caio",
        "Zeca",
    ]


def test_counts_each_status_and_the_expected_total() -> None:
    rows = [
        row("A", TodayStatus.WORKING),
        row("B", TodayStatus.WORKING),
        row("C", TodayStatus.ON_LUNCH),
        row("D", TodayStatus.FINISHED),
        row("E", TodayStatus.LATE),
        row("F", TodayStatus.NO_SHOW),
        row("G", TodayStatus.NOT_STARTED),
        row("H", TodayStatus.ABSENT),
        row("I", TodayStatus.HOLIDAY),
        row("J", TodayStatus.DAY_OFF),
        row("K", TodayStatus.DAY_OFF),
    ]

    _, counts = build_today_snapshot(rows)

    assert counts == TodayCounts(
        working=2,
        on_lunch=1,
        finished=1,
        late=1,
        no_show=1,
        not_started=1,
        absent=1,
        holiday=1,
        day_off=2,
        total=11,
        expected_today=7,
    )


def test_empty_list_gives_zeros() -> None:
    ordered, counts = build_today_snapshot([])

    assert ordered == []
    assert counts == TodayCounts(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
