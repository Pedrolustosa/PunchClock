from math import ceil

from punch_clock.modules.notifications.application.incomplete_day_checker import (
    IncompleteDayChecker,
)
from punch_clock.modules.notifications.application.mappers import to_notification_dto
from punch_clock.modules.notifications.application.ports.notification_repository import (
    NotificationRepository,
)
from punch_clock.modules.notifications.application.queries.list_my_notifications_query import (
    ListMyNotificationsQuery,
)
from punch_clock.modules.notifications.application.responses.paged_notifications_response import (
    PagedNotificationsResponse,
)
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.shared.unit_of_work import UnitOfWork


class ListMyNotificationsHandler:
    def __init__(
        self,
        notifications: NotificationRepository,
        users: UserRepository,
        checker: IncompleteDayChecker,
        unit_of_work: UnitOfWork,
    ) -> None:
        self._notifications = notifications
        self._users = users
        self._checker = checker
        self._unit_of_work = unit_of_work

    async def handle(self, query: ListMyNotificationsQuery) -> PagedNotificationsResponse:
        user = await self._users.get_by_id(query.user_id)
        if user is not None and await self._checker.check(user):
            await self._unit_of_work.commit()

        items, total = await self._notifications.search(
            query.user_id, query.unread_only, query.page, query.page_size
        )
        return PagedNotificationsResponse(
            items=[to_notification_dto(item) for item in items],
            page=query.page,
            page_size=query.page_size,
            total_items=total,
            total_pages=ceil(total / query.page_size),
            unread_count=await self._notifications.count_unread(query.user_id),
        )
