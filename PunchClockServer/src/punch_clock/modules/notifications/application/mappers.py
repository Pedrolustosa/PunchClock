from punch_clock.modules.notifications.application.dtos.notification_dto import NotificationDto
from punch_clock.modules.notifications.domain.notification import Notification


def to_notification_dto(notification: Notification) -> NotificationDto:
    return NotificationDto(
        id=notification.id,
        kind=notification.kind,
        params=notification.params,
        link=notification.link,
        created_at=notification.created_at,
        read_at=notification.read_at,
        is_read=notification.is_read,
    )
