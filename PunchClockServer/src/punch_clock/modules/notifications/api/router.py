from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status

from punch_clock.core.dependencies import (
    GetUnreadCountHandlerDep,
    ListMyNotificationsHandlerDep,
    MarkAllReadHandlerDep,
    MarkNotificationReadHandlerDep,
)
from punch_clock.core.security import CurrentUserDep
from punch_clock.modules.notifications.application.commands.mark_all_read_command import (
    MarkAllReadCommand,
)
from punch_clock.modules.notifications.application.commands.mark_notification_read_command import (
    MarkNotificationReadCommand,
)
from punch_clock.modules.notifications.application.dtos.read_all_result_dto import ReadAllResultDto
from punch_clock.modules.notifications.application.dtos.unread_count_dto import UnreadCountDto
from punch_clock.modules.notifications.application.queries.get_unread_count_query import (
    GetUnreadCountQuery,
)
from punch_clock.modules.notifications.application.queries.list_my_notifications_query import (
    ListMyNotificationsQuery,
)
from punch_clock.modules.notifications.application.requests.list_notifications_params import (
    ListNotificationsParams,
)
from punch_clock.modules.notifications.application.responses.paged_notifications_response import (
    PagedNotificationsResponse,
)

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


@router.get("")
async def list_my_notifications(
    params: Annotated[ListNotificationsParams, Query()],
    user: CurrentUserDep,
    handler: ListMyNotificationsHandlerDep,
) -> PagedNotificationsResponse:
    return await handler.handle(
        ListMyNotificationsQuery(
            user_id=user.user_id,
            unread_only=params.unread_only,
            page=params.page,
            page_size=params.page_size,
        )
    )


@router.get("/unread-count")
async def get_unread_count(
    user: CurrentUserDep, handler: GetUnreadCountHandlerDep
) -> UnreadCountDto:
    return await handler.handle(GetUnreadCountQuery(user_id=user.user_id))


@router.post("/read-all")
async def mark_all_read(user: CurrentUserDep, handler: MarkAllReadHandlerDep) -> ReadAllResultDto:
    return await handler.handle(MarkAllReadCommand(user_id=user.user_id))


@router.post("/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_notification_read(
    notification_id: UUID, user: CurrentUserDep, handler: MarkNotificationReadHandlerDep
) -> None:
    await handler.handle(
        MarkNotificationReadCommand(notification_id=notification_id, user_id=user.user_id)
    )
