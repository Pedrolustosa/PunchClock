from datetime import UTC, date, datetime

from punch_clock.modules.notifications.application.queries.get_unread_count_query import (
    GetUnreadCountQuery,
)
from punch_clock.modules.notifications.application.queries.list_my_notifications_query import (
    ListMyNotificationsQuery,
)
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.shared.notifications import NotificationKind
from tests.fakes import make_user
from tests.modules.notifications.helpers import NOW
from tests.modules.notifications.scenario import NotificationScenario
from tests.modules.timesheets.helpers import full_day, local_punch

ANA = make_user(email="ana@punchclock.dev")
CAIO = make_user(email="caio@punchclock.dev", is_active=False)


def open_day(user_id, day: date) -> list[Punch]:
    return [local_punch(user_id, day, PunchType.ENTRY, 8)]


async def list_for(scenario: NotificationScenario, user_id=ANA.id):
    return await scenario.list_handler().handle(ListMyNotificationsQuery(user_id=user_id))


async def test_incomplete_recent_day_creates_notification() -> None:
    scenario = NotificationScenario([ANA], open_day(ANA.id, date(2026, 12, 22)))

    result = await list_for(scenario)

    [stored] = scenario.notifications.notifications
    assert stored.kind == NotificationKind.INCOMPLETE_DAY
    assert stored.user_id == ANA.id
    assert stored.params == {"date": "2026-12-22"}
    assert stored.link == "/adjustments/new?date=2026-12-22"
    assert stored.dedupe_key == "IncompleteDay:2026-12-22"
    assert stored.created_at == NOW
    assert scenario.unit_of_work.commits == 1
    assert [item.kind for item in result.items] == [NotificationKind.INCOMPLETE_DAY]
    assert result.unread_count == 1


async def test_second_listing_does_not_duplicate() -> None:
    scenario = NotificationScenario([ANA], open_day(ANA.id, date(2026, 12, 22)))

    await list_for(scenario)
    result = await list_for(scenario)

    assert len(scenario.notifications.notifications) == 1
    assert result.total_items == 1
    assert scenario.unit_of_work.commits == 1


async def test_complete_days_create_nothing() -> None:
    punches = full_day(ANA.id, date(2026, 12, 21)) + full_day(ANA.id, date(2026, 12, 22))
    scenario = NotificationScenario([ANA], punches)

    result = await list_for(scenario)

    assert scenario.notifications.notifications == []
    assert result.total_items == 0
    assert scenario.unit_of_work.commits == 0


async def test_today_is_never_checked() -> None:
    scenario = NotificationScenario([ANA], open_day(ANA.id, date(2026, 12, 24)))

    await list_for(scenario)

    assert scenario.notifications.notifications == []


async def test_four_days_ago_is_out_of_window() -> None:
    scenario = NotificationScenario([ANA], open_day(ANA.id, date(2026, 12, 20)))

    await list_for(scenario)

    assert scenario.notifications.notifications == []
    assert scenario.unit_of_work.commits == 0


async def test_window_edges_are_checked() -> None:
    punches = open_day(ANA.id, date(2026, 12, 21)) + open_day(ANA.id, date(2026, 12, 23))
    scenario = NotificationScenario([ANA], punches)

    await list_for(scenario)

    keys = sorted(item.dedupe_key for item in scenario.notifications.notifications)
    assert keys == ["IncompleteDay:2026-12-21", "IncompleteDay:2026-12-23"]
    assert scenario.unit_of_work.commits == 1


async def test_window_crosses_month_turn() -> None:
    punches = open_day(ANA.id, date(2026, 12, 30)) + open_day(ANA.id, date(2026, 12, 31))
    scenario = NotificationScenario([ANA], punches, now=datetime(2027, 1, 2, 15, 0, tzinfo=UTC))

    await list_for(scenario)

    dates = sorted(item.params["date"] for item in scenario.notifications.notifications)
    assert dates == ["2026-12-30", "2026-12-31"]


async def test_inactive_user_is_not_checked() -> None:
    scenario = NotificationScenario([CAIO], open_day(CAIO.id, date(2026, 12, 22)))

    await list_for(scenario, CAIO.id)

    assert scenario.notifications.notifications == []
    assert scenario.unit_of_work.commits == 0


async def test_other_users_punches_do_not_notify() -> None:
    bia = make_user(email="bia@punchclock.dev")
    scenario = NotificationScenario([ANA, bia], open_day(bia.id, date(2026, 12, 22)))

    await list_for(scenario)

    assert scenario.notifications.notifications == []


async def test_unread_count_never_runs_the_check() -> None:
    scenario = NotificationScenario([ANA], open_day(ANA.id, date(2026, 12, 22)))

    result = await scenario.count_handler().handle(GetUnreadCountQuery(user_id=ANA.id))

    assert result.count == 0
    assert scenario.notifications.notifications == []
    assert scenario.unit_of_work.commits == 0
