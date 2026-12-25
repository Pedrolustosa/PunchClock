from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from punch_clock.modules.notifications.domain.notification import Notification
from punch_clock.shared.notifications import NotificationKind

NOW = datetime(2026, 12, 24, 15, 0, tzinfo=UTC)


def make_notification(
    user_id: UUID,
    minutes_ago: int = 0,
    read: bool = False,
    kind: NotificationKind = NotificationKind.ABSENCE_REGISTERED,
) -> Notification:
    created_at = NOW - timedelta(minutes=minutes_ago)
    return Notification(
        id=uuid4(),
        user_id=user_id,
        kind=kind,
        params={"absenceKind": "Vacation", "startDate": "2026-12-01", "endDate": "2026-12-02"},
        link="/absences",
        created_at=created_at,
        read_at=created_at if read else None,
    )
