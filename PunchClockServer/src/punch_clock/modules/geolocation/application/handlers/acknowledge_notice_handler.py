from datetime import UTC

from punch_clock.modules.geolocation.application.commands.acknowledge_notice_command import (
    AcknowledgeNoticeCommand,
)
from punch_clock.modules.geolocation.application.ports.acknowledgement_repository import (
    AcknowledgementRepository,
)
from punch_clock.modules.geolocation.domain.notice import NOTICE_VERSION
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.clock import Clock
from punch_clock.shared.unit_of_work import UnitOfWork


class AcknowledgeNoticeHandler:
    def __init__(
        self,
        acknowledgements: AcknowledgementRepository,
        clock: Clock,
        unit_of_work: UnitOfWork,
        audit: AuditLogger,
    ) -> None:
        self._acknowledgements = acknowledgements
        self._clock = clock
        self._unit_of_work = unit_of_work
        self._audit = audit

    async def handle(self, command: AcknowledgeNoticeCommand) -> None:
        if await self._acknowledgements.get_version(command.user_id) == NOTICE_VERSION:
            return
        await self._acknowledgements.upsert(
            command.user_id, NOTICE_VERSION, self._clock.now().astimezone(UTC)
        )
        await self._audit.record(
            AuditEvent.of(
                AuditAction.GEOLOCATION_NOTICE_ACKNOWLEDGED,
                command.user_id,
                command.user_id,
                command.user_id,
                {"version": NOTICE_VERSION},
            )
        )
        await self._unit_of_work.commit()
