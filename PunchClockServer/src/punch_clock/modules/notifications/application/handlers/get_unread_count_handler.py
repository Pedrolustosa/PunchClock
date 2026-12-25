from punch_clock.modules.notifications.application.dtos.unread_count_dto import UnreadCountDto
from punch_clock.modules.notifications.application.ports.notification_repository import (
    NotificationRepository,
)
from punch_clock.modules.notifications.application.queries.get_unread_count_query import (
    GetUnreadCountQuery,
)


class GetUnreadCountHandler:
    def __init__(self, notifications: NotificationRepository) -> None:
        self._notifications = notifications

    async def handle(self, query: GetUnreadCountQuery) -> UnreadCountDto:
        return UnreadCountDto(count=await self._notifications.count_unread(query.user_id))
