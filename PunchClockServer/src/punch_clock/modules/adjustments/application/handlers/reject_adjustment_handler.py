from datetime import UTC

from punch_clock.modules.adjustments.application.commands.reject_adjustment_command import (
    RejectAdjustmentCommand,
)
from punch_clock.modules.adjustments.application.dtos.admin_adjustment_dto import (
    AdminAdjustmentDto,
)
from punch_clock.modules.adjustments.application.mappers import to_admin_adjustment_dtos
from punch_clock.modules.adjustments.application.ports.adjustment_repository import (
    AdjustmentRepository,
)
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.adjustments.domain.exceptions import (
    AdjustmentNotFoundError,
    AdjustmentNotPendingError,
    CannotDecideOwnAdjustmentError,
)
from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger, free_text_summary
from punch_clock.shared.clock import Clock
from punch_clock.shared.month_lock import MonthLock
from punch_clock.shared.notifications import (
    NotificationKind,
    NotificationPublisher,
    NotificationRequest,
)
from punch_clock.shared.team_access import TeamAccess
from punch_clock.shared.unit_of_work import UnitOfWork


class RejectAdjustmentHandler:
    def __init__(
        self,
        adjustments: AdjustmentRepository,
        punches: PunchRepository,
        users: UserRepository,
        clock: Clock,
        unit_of_work: UnitOfWork,
        month_lock: MonthLock,
        audit: AuditLogger,
        team: TeamAccess,
        notifications: NotificationPublisher,
    ) -> None:
        self._team = team
        self._adjustments = adjustments
        self._punches = punches
        self._users = users
        self._clock = clock
        self._unit_of_work = unit_of_work
        self._month_lock = month_lock
        self._audit = audit
        self._notifications = notifications

    async def handle(self, command: RejectAdjustmentCommand) -> AdminAdjustmentDto:
        request = await self._adjustments.get_by_id(command.adjustment_id)
        if request is None:
            raise AdjustmentNotFoundError()
        if request.user_id == command.actor.user_id:
            raise CannotDecideOwnAdjustmentError()
        await self._team.ensure_can_access(command.actor, request.user_id)
        await self._month_lock.ensure_open(request.work_date)

        now = self._clock.now().astimezone(UTC)
        rejected = request.reject(command.actor.user_id, now, command.note)
        if not await self._adjustments.claim_pending(
            request.id,
            command.actor.user_id,
            now,
            AdjustmentStatus.REJECTED,
            rejected.decision_note,
        ):
            await self._unit_of_work.rollback()
            raise AdjustmentNotPendingError("decided")
        await self._audit.record(
            AuditEvent.of(
                AuditAction.ADJUSTMENT_REJECTED,
                request.id,
                command.actor.user_id,
                request.user_id,
                {
                    "kind": request.kind,
                    "workDate": request.work_date,
                    **free_text_summary(rejected.decision_note),
                },
            )
        )
        await self._notifications.publish(
            NotificationRequest(
                kind=NotificationKind.ADJUSTMENT_REJECTED,
                params={
                    "adjustmentKind": request.kind.value,
                    "workDate": request.work_date.isoformat(),
                    "note": rejected.decision_note,
                },
                link="/adjustments",
                actor_id=command.actor.user_id,
                recipient_ids=(request.user_id,),
            )
        )
        await self._unit_of_work.commit()
        return (await to_admin_adjustment_dtos([rejected], self._punches, self._users))[0]
