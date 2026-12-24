from datetime import UTC

from punch_clock.modules.adjustments.application.commands.cancel_adjustment_command import (
    CancelAdjustmentCommand,
)
from punch_clock.modules.adjustments.application.dtos.adjustment_dto import AdjustmentDto
from punch_clock.modules.adjustments.application.mappers import to_adjustment_dtos
from punch_clock.modules.adjustments.application.ports.adjustment_repository import (
    AdjustmentRepository,
)
from punch_clock.modules.adjustments.domain.exceptions import AdjustmentNotFoundError
from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.clock import Clock
from punch_clock.shared.unit_of_work import UnitOfWork


class CancelAdjustmentHandler:
    def __init__(
        self,
        adjustments: AdjustmentRepository,
        punches: PunchRepository,
        clock: Clock,
        unit_of_work: UnitOfWork,
        audit: AuditLogger,
    ) -> None:
        self._adjustments = adjustments
        self._punches = punches
        self._clock = clock
        self._unit_of_work = unit_of_work
        self._audit = audit

    async def handle(self, command: CancelAdjustmentCommand) -> AdjustmentDto:
        request = await self._adjustments.get_by_id_for_user(command.adjustment_id, command.user_id)
        if request is None:
            raise AdjustmentNotFoundError()

        cancelled = request.cancel(self._clock.now().astimezone(UTC))
        await self._adjustments.update(cancelled)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.ADJUSTMENT_CANCELLED,
                request.id,
                command.user_id,
                command.user_id,
                {"kind": request.kind, "workDate": request.work_date},
            )
        )
        await self._unit_of_work.commit()
        return (await to_adjustment_dtos([cancelled], self._punches))[0]
