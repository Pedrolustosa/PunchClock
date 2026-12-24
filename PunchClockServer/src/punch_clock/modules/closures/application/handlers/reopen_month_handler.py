from punch_clock.modules.closures.application.commands.reopen_month_command import (
    ReopenMonthCommand,
)
from punch_clock.modules.closures.application.ports.closure_repository import (
    ClosureRepository,
)
from punch_clock.modules.closures.domain.exceptions import ClosureNotFoundError
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.unit_of_work import UnitOfWork


class ReopenMonthHandler:
    def __init__(
        self,
        closures: ClosureRepository,
        unit_of_work: UnitOfWork,
        audit: AuditLogger,
    ) -> None:
        self._closures = closures
        self._unit_of_work = unit_of_work
        self._audit = audit

    async def handle(self, command: ReopenMonthCommand) -> None:
        closure = await self._closures.get_by_month(command.month)
        if closure is None:
            raise ClosureNotFoundError()
        await self._closures.delete(closure)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.MONTH_CLOSURE_REOPENED,
                closure.month,
                command.actor_id,
                None,
                {"month": closure.month},
            )
        )
        await self._unit_of_work.commit()
