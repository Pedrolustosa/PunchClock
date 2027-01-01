from punch_clock.modules.inconsistencies.application.commands.restore_finding_command import (
    RestoreFindingCommand,
)
from punch_clock.modules.inconsistencies.application.mappers import finding_entity_id
from punch_clock.modules.inconsistencies.application.ports.dismissal_repository import (
    DismissalRepository,
)
from punch_clock.modules.inconsistencies.domain.exceptions import DismissalNotFoundError
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger, free_text_summary
from punch_clock.shared.team_access import TeamAccess
from punch_clock.shared.unit_of_work import UnitOfWork


class RestoreFindingHandler:
    def __init__(
        self,
        team: TeamAccess,
        dismissals: DismissalRepository,
        unit_of_work: UnitOfWork,
        audit: AuditLogger,
    ) -> None:
        self._team = team
        self._dismissals = dismissals
        self._unit_of_work = unit_of_work
        self._audit = audit

    async def handle(self, command: RestoreFindingCommand) -> None:
        await self._team.ensure_can_access(command.actor, command.user_id)
        dismissal = await self._dismissals.get(command.user_id, command.work_date, command.code)
        if dismissal is None:
            raise DismissalNotFoundError()
        await self._dismissals.remove(dismissal)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.INCONSISTENCY_RESTORED,
                finding_entity_id(command.user_id, command.work_date, command.code),
                command.actor.user_id,
                command.user_id,
                {
                    "workDate": command.work_date,
                    "code": command.code,
                    **free_text_summary(dismissal.note),
                },
            )
        )
        await self._unit_of_work.commit()
