from datetime import UTC
from uuid import uuid4
from zoneinfo import ZoneInfo

from punch_clock.modules.adjustments.application.ports.adjustment_repository import (
    AdjustmentRepository,
)
from punch_clock.modules.closures.application.commands.close_month_command import (
    CloseMonthCommand,
)
from punch_clock.modules.closures.application.mappers import (
    to_closure_dto,
    to_employee_snapshot_dto,
)
from punch_clock.modules.closures.application.ports.closure_repository import (
    ClosureRepository,
)
from punch_clock.modules.closures.application.responses.closure_detail_response import (
    ClosureDetailResponse,
)
from punch_clock.modules.closures.application.snapshot_builder import SnapshotBuilder
from punch_clock.modules.closures.domain.closure import MonthClosure
from punch_clock.modules.closures.domain.exceptions import (
    ClosureBlockedError,
    MonthAlreadyClosedError,
    MonthNotEndedError,
)
from punch_clock.modules.closures.domain.month_key import has_ended, month_bounds
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.clock import Clock
from punch_clock.shared.notifications import (
    NotificationKind,
    NotificationPublisher,
    NotificationRequest,
)
from punch_clock.shared.unit_of_work import UnitOfWork


class CloseMonthHandler:
    def __init__(
        self,
        closures: ClosureRepository,
        adjustments: AdjustmentRepository,
        users: UserRepository,
        builder: SnapshotBuilder,
        clock: Clock,
        time_zone: ZoneInfo,
        unit_of_work: UnitOfWork,
        audit: AuditLogger,
        notifications: NotificationPublisher,
    ) -> None:
        self._closures = closures
        self._adjustments = adjustments
        self._users = users
        self._builder = builder
        self._clock = clock
        self._time_zone = time_zone
        self._unit_of_work = unit_of_work
        self._audit = audit
        self._notifications = notifications

    async def handle(self, command: CloseMonthCommand) -> ClosureDetailResponse:
        first_day, last_day = month_bounds(command.month)
        now = self._clock.now().astimezone(UTC)
        if not has_ended(command.month, now.astimezone(self._time_zone).date()):
            raise MonthNotEndedError()
        if await self._closures.get_by_month(command.month) is not None:
            raise MonthAlreadyClosedError(command.month)
        pending = await self._adjustments.count_pending_in_period(first_day, last_day)
        if pending:
            raise ClosureBlockedError(pending)

        closure = MonthClosure(
            id=uuid4(), month=command.month, closed_by=command.actor_id, closed_at=now
        )
        employees = await self._builder.build(command.month, closure.id)
        await self._closures.add(closure, [item.snapshot for item in employees])
        await self._audit.record(
            AuditEvent.of(
                AuditAction.MONTH_CLOSURE_CLOSED,
                closure.month,
                command.actor_id,
                None,
                {"month": closure.month, "employeeCount": len(employees)},
            )
        )
        if employees:
            await self._notifications.publish(
                NotificationRequest(
                    kind=NotificationKind.MONTH_CLOSED,
                    params={"month": closure.month},
                    link=f"/timesheet?month={closure.month}",
                    actor_id=command.actor_id,
                    recipient_ids=tuple(item.user.id for item in employees),
                )
            )
        await self._unit_of_work.commit()

        admin = await self._users.get_by_id(command.actor_id)
        names = {admin.id: admin.full_name} if admin else {}
        return ClosureDetailResponse(
            closure=to_closure_dto(closure, names, len(employees)),
            employees=[to_employee_snapshot_dto(item.user, item.snapshot) for item in employees],
        )
