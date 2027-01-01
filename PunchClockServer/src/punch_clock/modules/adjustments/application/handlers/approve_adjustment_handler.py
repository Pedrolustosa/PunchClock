from collections.abc import Sequence
from datetime import UTC
from typing import Any

from punch_clock.modules.adjustments.application.commands.approve_adjustment_command import (
    ApproveAdjustmentCommand,
)
from punch_clock.modules.adjustments.application.dtos.admin_adjustment_dto import (
    AdminAdjustmentDto,
)
from punch_clock.modules.adjustments.application.mappers import to_admin_adjustment_dtos
from punch_clock.modules.adjustments.application.ports.adjustment_repository import (
    AdjustmentRepository,
)
from punch_clock.modules.adjustments.domain.adjustment_kind import AdjustmentKind
from punch_clock.modules.adjustments.domain.adjustment_request import AdjustmentRequest
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.adjustments.domain.check_adjustment import check_adjustment
from punch_clock.modules.adjustments.domain.exceptions import (
    AdjustmentNotApplicableError,
    AdjustmentNotFoundError,
    AdjustmentNotPendingError,
    CannotDecideOwnAdjustmentError,
    InvalidAdjustmentError,
)
from punch_clock.modules.adjustments.domain.punch_snapshot import PunchSnapshot
from punch_clock.modules.punches.application.day_validation import Punch
from punch_clock.modules.punches.application.ports.punch_corrector import PunchCorrector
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


def punch_list(punches: Sequence[Punch | PunchSnapshot]) -> list[dict[str, Any]]:
    return [
        {"type": punch.type, "punchedAt": punch.punched_at}
        for punch in sorted(punches, key=lambda item: item.punched_at)
    ]


class ApproveAdjustmentHandler:
    def __init__(
        self,
        adjustments: AdjustmentRepository,
        punches: PunchRepository,
        corrector: PunchCorrector,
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
        self._corrector = corrector
        self._users = users
        self._clock = clock
        self._unit_of_work = unit_of_work
        self._month_lock = month_lock
        self._audit = audit
        self._notifications = notifications

    async def handle(self, command: ApproveAdjustmentCommand) -> AdminAdjustmentDto:
        request = await self._adjustments.get_by_id(command.adjustment_id)
        if request is None:
            raise AdjustmentNotFoundError()
        if request.user_id == command.actor.user_id:
            raise CannotDecideOwnAdjustmentError()
        await self._team.ensure_can_access(command.actor, request.user_id)
        await self._month_lock.ensure_open(request.work_date)

        now = self._clock.now().astimezone(UTC)
        approved = request.approve(command.actor.user_id, now, command.note)
        try:
            if not await self._adjustments.claim_pending(
                request.id,
                command.actor.user_id,
                now,
                AdjustmentStatus.APPROVED,
                approved.decision_note,
            ):
                raise AdjustmentNotPendingError("decided")
            day_before, day_after = await self._apply(request)
            await self._audit.record(
                AuditEvent.of(
                    AuditAction.ADJUSTMENT_APPROVED,
                    request.id,
                    command.actor.user_id,
                    request.user_id,
                    {
                        "kind": request.kind,
                        "workDate": request.work_date,
                        **free_text_summary(approved.decision_note),
                        "dayBefore": day_before,
                        "dayAfter": day_after,
                    },
                )
            )
            await self._notifications.publish(
                NotificationRequest(
                    kind=NotificationKind.ADJUSTMENT_APPROVED,
                    params={
                        "adjustmentKind": request.kind.value,
                        "workDate": request.work_date.isoformat(),
                        "note": approved.decision_note,
                    },
                    link="/adjustments",
                    actor_id=command.actor.user_id,
                    recipient_ids=(request.user_id,),
                )
            )
            await self._unit_of_work.commit()
        except Exception:
            await self._unit_of_work.rollback()
            raise
        return (await to_admin_adjustment_dtos([approved], self._punches, self._users))[0]

    async def _apply(
        self, request: AdjustmentRequest
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        day = await self._punches.list_by_user_and_date(request.user_id, request.work_date)
        try:
            after = check_adjustment(
                [PunchSnapshot(punch.type, punch.punched_at, punch.id) for punch in day], request
            )
        except InvalidAdjustmentError as error:
            raise AdjustmentNotApplicableError(error.message) from error

        if request.kind == AdjustmentKind.ADD:
            added = next(punch for punch in after if punch.punch_id is None)
            await self._corrector.add(
                request.user_id, request.work_date, added.type, added.punched_at
            )
            return punch_list(day), punch_list(after)
        target = next(punch for punch in day if punch.id == request.punch_id)
        if request.kind == AdjustmentKind.CHANGE:
            changed = next(punch for punch in after if punch.punch_id == target.id)
            await self._corrector.change_time(target.id, changed.punched_at)
        else:
            await self._corrector.remove(target.id)
        return punch_list(day), punch_list(after)
