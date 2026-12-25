from punch_clock.modules.notifications.application.dtos.notification_dto import NotificationDto
from punch_clock.shared.schemas import CamelModel


class PagedNotificationsResponse(CamelModel):
    items: list[NotificationDto]
    page: int
    page_size: int
    total_items: int
    total_pages: int
    unread_count: int
