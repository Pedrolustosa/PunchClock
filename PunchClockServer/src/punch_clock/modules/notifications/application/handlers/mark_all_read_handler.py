from datetime import UTC

from punch_clock.modules.notifications.application.commands.mark_all_read_command import (
    MarkAllReadCommand,
)
from punch_clock.modules.notifications.application.dtos.read_all_result_dto import ReadAllResultDto
from punch_clock.modules.notifications.application.ports.notification_repository import (
    NotificationRepository,
)
from punch_clock.shared.clock import Clock
from punch_clock.shared.unit_of_work import UnitOfWork


class MarkAllReadHandler:
    def __init__(
        self, notifications: NotificationRepository, clock: Clock, unit_of_work: UnitOfWork
    ) -> None:
        self._notifications = notifications
        self._clock = clock
        self._unit_of_work = unit_of_work

    async def handle(self, command: MarkAllReadCommand) -> ReadAllResultDto:
        now = self._clock.now().astimezone(UTC)
        updated = await self._notifications.mark_all_read(command.user_id, now)
        await self._unit_of_work.commit()
        return ReadAllResultDto(updated=updated)
