from datetime import UTC, datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from punch_clock.modules.adjustments.application.commands.create_adjustment_command import (
    CreateAdjustmentCommand,
)
from punch_clock.modules.adjustments.application.dtos.adjustment_dto import AdjustmentDto
from punch_clock.modules.adjustments.application.mappers import to_adjustment_dto
from punch_clock.modules.adjustments.application.ports.adjustment_repository import (
    AdjustmentRepository,
)
from punch_clock.modules.adjustments.domain.adjustment_request import AdjustmentRequest
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.adjustments.domain.check_adjustment import check_adjustment
from punch_clock.modules.adjustments.domain.exceptions import (
    AdjustmentOutOfWindowError,
    DuplicatePendingAdjustmentError,
    InvalidAdjustmentError,
    TargetPunchNotFoundError,
)
from punch_clock.modules.adjustments.domain.punch_snapshot import PunchSnapshot
from punch_clock.modules.punches.application.day_validation import Punch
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
from punch_clock.shared.unit_of_work import UnitOfWork


class CreateAdjustmentHandler:
    def __init__(
        self,
        adjustments: AdjustmentRepository,
        punches: PunchRepository,
        clock: Clock,
        time_zone: ZoneInfo,
        window_days: int,
        unit_of_work: UnitOfWork,
        month_lock: MonthLock,
        audit: AuditLogger,
        users: UserRepository,
        notifications: NotificationPublisher,
    ) -> None:
        self._adjustments = adjustments
        self._punches = punches
        self._clock = clock
        self._time_zone = time_zone
        self._window_days = window_days
        self._unit_of_work = unit_of_work
        self._month_lock = month_lock
        self._audit = audit
        self._users = users
        self._notifications = notifications

    async def handle(self, command: CreateAdjustmentCommand) -> AdjustmentDto:
        now = self._clock.now().astimezone(UTC)
        today = now.astimezone(self._time_zone).date()
        earliest = today - timedelta(days=self._window_days)
        if not earliest <= command.work_date <= today:
            raise AdjustmentOutOfWindowError(earliest, today)
        await self._month_lock.ensure_open(command.work_date)

        requested_at = None
        if command.requested_time is not None:
            requested_at = datetime.combine(
                command.work_date, command.requested_time, tzinfo=self._time_zone
            ).astimezone(UTC)
            if requested_at > now:
                raise InvalidAdjustmentError(
                    "The requested time cannot be in the future.", field="requestedTime"
                )

        target = await self._load_target(command)
        punch_type = target.type if target else command.punch_type
        if await self._adjustments.exists_pending(
            command.user_id, command.kind, command.work_date, punch_type, command.punch_id
        ):
            raise DuplicatePendingAdjustmentError()

        request = AdjustmentRequest(
            id=uuid4(),
            user_id=command.user_id,
            work_date=command.work_date,
            kind=command.kind,
            punch_type=punch_type,
            punch_id=command.punch_id,
            requested_at=requested_at,
            reason=command.reason.strip(),
            status=AdjustmentStatus.PENDING,
            created_at=now,
            updated_at=now,
        )
        day = await self._punches.list_by_user_and_date(command.user_id, command.work_date)
        check_adjustment(
            [PunchSnapshot(punch.type, punch.punched_at, punch.id) for punch in day], request
        )

        await self._adjustments.add(request)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.ADJUSTMENT_CREATED,
                request.id,
                command.user_id,
                command.user_id,
                {
                    "kind": request.kind,
                    "workDate": request.work_date,
                    "punchType": request.punch_type,
                    "requestedAt": request.requested_at,
                    **free_text_summary(request.reason),
                },
            )
        )
        requester = await self._users.get_by_id(command.user_id)
        await self._notifications.publish(
            NotificationRequest(
                kind=NotificationKind.ADJUSTMENT_REQUESTED,
                params={
                    "employeeName": requester.full_name if requester else None,
                    "adjustmentKind": request.kind.value,
                    "workDate": request.work_date.isoformat(),
                },
                link=f"/adjustments/review/{request.id}",
                actor_id=command.user_id,
                approvers_of=command.user_id,
            )
        )
        await self._unit_of_work.commit()
        return to_adjustment_dto(request, target.punched_at if target else None)

    async def _load_target(self, command: CreateAdjustmentCommand) -> Punch | None:
        if command.punch_id is None:
            return None
        target = await self._punches.get_by_id(command.punch_id)
        if target is None or target.user_id != command.user_id:
            raise TargetPunchNotFoundError()
        if target.work_date != command.work_date:
            raise InvalidAdjustmentError(
                "The punch does not belong to the informed day.", field="workDate"
            )
        return target
