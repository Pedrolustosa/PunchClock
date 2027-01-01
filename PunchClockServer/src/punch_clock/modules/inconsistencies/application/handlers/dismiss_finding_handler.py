from datetime import UTC
from uuid import uuid4

from punch_clock.modules.inconsistencies.application.commands.dismiss_finding_command import (
    DismissFindingCommand,
)
from punch_clock.modules.inconsistencies.application.mappers import finding_entity_id
from punch_clock.modules.inconsistencies.application.ports.dismissal_repository import (
    DismissalRepository,
)
from punch_clock.modules.inconsistencies.application.services.finding_service import FindingService
from punch_clock.modules.inconsistencies.domain.dismissal import Dismissal
from punch_clock.modules.inconsistencies.domain.exceptions import FindingAlreadyDismissedError
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger, free_text_summary
from punch_clock.shared.clock import Clock
from punch_clock.shared.unit_of_work import UnitOfWork


class DismissFindingHandler:
    def __init__(
        self,
        service: FindingService,
        dismissals: DismissalRepository,
        users: UserRepository,
        clock: Clock,
        unit_of_work: UnitOfWork,
        audit: AuditLogger,
    ) -> None:
        self._service = service
        self._dismissals = dismissals
        self._users = users
        self._clock = clock
        self._unit_of_work = unit_of_work
        self._audit = audit

    async def handle(self, command: DismissFindingCommand) -> None:
        view = await self._service.find(
            command.actor, command.user_id, command.work_date, command.code
        )
        if view.dismissed:
            raise FindingAlreadyDismissedError()
        actor = await self._users.get_by_id(command.actor.user_id)
        dismissal = Dismissal(
            id=uuid4(),
            user_id=command.user_id,
            work_date=command.work_date,
            code=command.code,
            note=command.note,
            dismissed_by_id=command.actor.user_id,
            dismissed_by_name=actor.full_name if actor else "",
            dismissed_at=self._clock.now().astimezone(UTC),
        )
        await self._dismissals.add(dismissal)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.INCONSISTENCY_DISMISSED,
                finding_entity_id(command.user_id, command.work_date, command.code),
                command.actor.user_id,
                command.user_id,
                {
                    "workDate": command.work_date,
                    "code": command.code,
                    "severity": view.finding.severity,
                    **free_text_summary(command.note),
                },
            )
        )
        await self._unit_of_work.commit()
