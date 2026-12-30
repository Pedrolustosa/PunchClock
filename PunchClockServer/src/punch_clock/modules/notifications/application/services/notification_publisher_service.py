from datetime import UTC
from uuid import UUID, uuid4

from punch_clock.modules.notifications.application.ports.notification_repository import (
    NotificationRepository,
)
from punch_clock.modules.notifications.domain.exceptions import UnsafeNotificationLinkError
from punch_clock.modules.notifications.domain.notification import Notification
from punch_clock.modules.notifications.domain.safe_link import is_safe_link
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.shared.clock import Clock
from punch_clock.shared.notifications import NotificationParams, NotificationRequest

MAX_NOTE_LENGTH = 200


def clean_params(params: NotificationParams) -> NotificationParams:
    cleaned = dict(params)
    note = cleaned.get("note")
    if isinstance(note, str):
        cleaned["note"] = note[:MAX_NOTE_LENGTH]
    return cleaned


class NotificationPublisherService:
    def __init__(
        self, users: UserRepository, notifications: NotificationRepository, clock: Clock
    ) -> None:
        self._users = users
        self._notifications = notifications
        self._clock = clock

    async def publish(self, request: NotificationRequest) -> None:
        if not is_safe_link(request.link):
            raise UnsafeNotificationLinkError(request.link)

        candidates = (
            list(request.recipient_ids)
            if request.recipient_ids
            else await self._approvers_of(request.approvers_of)
        )
        excluded = {request.actor_id, request.approvers_of}
        recipients = [user_id for user_id in dict.fromkeys(candidates) if user_id not in excluded]
        if request.dedupe_key is not None:
            recipients = [
                user_id
                for user_id in recipients
                if not await self._notifications.exists_by_dedupe_key(user_id, request.dedupe_key)
            ]
        if not recipients:
            return

        now = self._clock.now().astimezone(UTC)
        params = clean_params(request.params)
        await self._notifications.add_many(
            [
                Notification(
                    id=uuid4(),
                    user_id=user_id,
                    kind=request.kind,
                    params=params,
                    link=request.link,
                    created_at=now,
                    dedupe_key=request.dedupe_key,
                )
                for user_id in recipients
            ]
        )

    async def _approvers_of(self, requester_id: UUID | None) -> list[UUID]:
        if requester_id is None:
            return []
        requester = await self._users.get_by_id(requester_id)
        if requester is not None and requester.manager_id is not None:
            manager = await self._users.get_by_id(requester.manager_id)
            if manager is not None and manager.is_active:
                return [manager.id]
        return await self._users.get_company_approver_ids()
