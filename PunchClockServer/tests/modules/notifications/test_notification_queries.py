from datetime import timedelta
from uuid import uuid4

import pytest

from punch_clock.modules.notifications.application.commands.mark_all_read_command import (
    MarkAllReadCommand,
)
from punch_clock.modules.notifications.application.commands.mark_notification_read_command import (
    MarkNotificationReadCommand,
)
from punch_clock.modules.notifications.application.queries.get_unread_count_query import (
    GetUnreadCountQuery,
)
from punch_clock.modules.notifications.application.queries.list_my_notifications_query import (
    ListMyNotificationsQuery,
)
from punch_clock.modules.notifications.domain.exceptions import NotificationNotFoundError
from tests.fakes import make_user
from tests.modules.notifications.helpers import NOW, make_notification
from tests.modules.notifications.scenario import NotificationScenario

ANA = make_user(email="ana@punchclock.dev")
BIA = make_user(email="bia@punchclock.dev")


def listing(**changes: object) -> ListMyNotificationsQuery:
    values: dict[str, object] = {"user_id": ANA.id}
    values.update(changes)
    return ListMyNotificationsQuery(**values)


async def test_lists_only_own_notifications_newest_first() -> None:
    older = make_notification(ANA.id, minutes_ago=30)
    newer = make_notification(ANA.id, minutes_ago=5)
    foreign = make_notification(BIA.id)
    scenario = NotificationScenario([ANA, BIA], notifications=[older, foreign, newer])

    result = await scenario.list_handler().handle(listing())

    assert [item.id for item in result.items] == [newer.id, older.id]
    assert result.total_items == 2
    assert result.page == 1
    assert result.page_size == 20
    assert result.total_pages == 1
    assert result.items[0].is_read is False
    assert result.items[0].link == "/absences"


async def test_same_instant_is_ordered_by_id() -> None:
    first = make_notification(ANA.id)
    second = make_notification(ANA.id)
    scenario = NotificationScenario([ANA], notifications=[first, second])

    result = await scenario.list_handler().handle(listing())

    expected = sorted([first.id, second.id], key=str, reverse=True)
    assert [item.id for item in result.items] == expected


async def test_unread_only_filters_read_ones() -> None:
    read = make_notification(ANA.id, minutes_ago=1, read=True)
    unread = make_notification(ANA.id, minutes_ago=2)
    scenario = NotificationScenario([ANA], notifications=[read, unread])

    result = await scenario.list_handler().handle(listing(unread_only=True))

    assert [item.id for item in result.items] == [unread.id]
    assert result.total_items == 1


async def test_paginates_and_reports_unread_count_for_all_items() -> None:
    items = [make_notification(ANA.id, minutes_ago=index, read=index < 5) for index in range(25)]
    scenario = NotificationScenario([ANA], notifications=items)

    first = await scenario.list_handler().handle(listing(page=1, page_size=10))
    last = await scenario.list_handler().handle(listing(page=3, page_size=10))

    assert first.total_pages == 3
    assert first.total_items == 25
    assert [item.id for item in first.items] == [item.id for item in items[:10]]
    assert [item.id for item in last.items] == [item.id for item in items[20:]]
    assert first.unread_count == 20
    assert last.unread_count == 20


async def test_empty_listing_has_zero_pages() -> None:
    scenario = NotificationScenario([ANA])

    result = await scenario.list_handler().handle(listing())

    assert result.items == []
    assert result.total_pages == 0
    assert result.unread_count == 0


async def test_unread_count_ignores_read_and_foreign() -> None:
    notifications = [
        make_notification(ANA.id),
        make_notification(ANA.id, read=True),
        make_notification(BIA.id),
    ]
    scenario = NotificationScenario([ANA, BIA], notifications=notifications)

    result = await scenario.count_handler().handle(GetUnreadCountQuery(user_id=ANA.id))

    assert result.count == 1


async def test_mark_read_sets_clock_time_with_one_commit() -> None:
    notification = make_notification(ANA.id, minutes_ago=10)
    scenario = NotificationScenario([ANA], notifications=[notification])

    await scenario.read_handler().handle(
        MarkNotificationReadCommand(notification_id=notification.id, user_id=ANA.id)
    )

    [stored] = scenario.notifications.notifications
    assert stored.read_at == NOW
    assert scenario.unit_of_work.commits == 1


async def test_mark_read_is_idempotent() -> None:
    notification = make_notification(ANA.id, minutes_ago=10, read=True)
    scenario = NotificationScenario([ANA], notifications=[notification])

    await scenario.read_handler().handle(
        MarkNotificationReadCommand(notification_id=notification.id, user_id=ANA.id)
    )

    [stored] = scenario.notifications.notifications
    assert stored.read_at == NOW - timedelta(minutes=10)


@pytest.mark.parametrize("owner", ["other", "missing"])
async def test_mark_read_of_foreign_or_missing_is_not_found(owner: str) -> None:
    notification = make_notification(BIA.id)
    scenario = NotificationScenario([ANA, BIA], notifications=[notification])
    target = notification.id if owner == "other" else uuid4()

    with pytest.raises(NotificationNotFoundError):
        await scenario.read_handler().handle(
            MarkNotificationReadCommand(notification_id=target, user_id=ANA.id)
        )

    assert scenario.notifications.notifications == [notification]
    assert scenario.unit_of_work.commits == 0


async def test_mark_all_read_returns_count_and_zeroes_counter() -> None:
    notifications = [
        make_notification(ANA.id),
        make_notification(ANA.id, minutes_ago=1),
        make_notification(ANA.id, minutes_ago=2, read=True),
        make_notification(BIA.id),
    ]
    scenario = NotificationScenario([ANA, BIA], notifications=notifications)

    result = await scenario.read_all_handler().handle(MarkAllReadCommand(user_id=ANA.id))

    assert result.updated == 2
    assert scenario.unit_of_work.commits == 1
    ana = await scenario.count_handler().handle(GetUnreadCountQuery(user_id=ANA.id))
    bia = await scenario.count_handler().handle(GetUnreadCountQuery(user_id=BIA.id))
    assert ana.count == 0
    assert bia.count == 1
    again = await scenario.read_all_handler().handle(MarkAllReadCommand(user_id=ANA.id))
    assert again.updated == 0
