from datetime import UTC

from punch_clock.modules.notifications.application.commands.mark_notification_read_command import (
    MarkNotificationReadCommand,
)
from punch_clock.modules.notifications.application.ports.notification_repository import (
    NotificationRepository,
)
from punch_clock.modules.notifications.domain.exceptions import NotificationNotFoundError
from punch_clock.shared.clock import Clock
from punch_clock.shared.unit_of_work import UnitOfWork


class MarkNotificationReadHandler:
    def __init__(
        self, notifications: NotificationRepository, clock: Clock, unit_of_work: UnitOfWork
    ) -> None:
        self._notifications = notifications
        self._clock = clock
        self._unit_of_work = unit_of_work

    async def handle(self, command: MarkNotificationReadCommand) -> None:
        now = self._clock.now().astimezone(UTC)
        if not await self._notifications.mark_read(command.notification_id, command.user_id, now):
            raise NotificationNotFoundError()
        await self._unit_of_work.commit()
