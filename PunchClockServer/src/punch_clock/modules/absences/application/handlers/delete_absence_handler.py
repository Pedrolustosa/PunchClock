from punch_clock.modules.absences.application.commands.delete_absence_command import (
    DeleteAbsenceCommand,
)
from punch_clock.modules.absences.application.ports.absence_repository import (
    AbsenceRepository,
)
from punch_clock.modules.absences.domain.exceptions import AbsenceNotFoundError
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.month_lock import MonthLock
from punch_clock.shared.notifications import (
    NotificationKind,
    NotificationPublisher,
    NotificationRequest,
)
from punch_clock.shared.unit_of_work import UnitOfWork


class DeleteAbsenceHandler:
    def __init__(
        self,
        absences: AbsenceRepository,
        unit_of_work: UnitOfWork,
        month_lock: MonthLock,
        audit: AuditLogger,
        notifications: NotificationPublisher,
    ) -> None:
        self._absences = absences
        self._unit_of_work = unit_of_work
        self._month_lock = month_lock
        self._audit = audit
        self._notifications = notifications

    async def handle(self, command: DeleteAbsenceCommand) -> None:
        absence = await self._absences.get_by_id(command.absence_id)
        if absence is None:
            raise AbsenceNotFoundError()
        await self._month_lock.ensure_period_open(absence.start_date, absence.end_date)
        await self._absences.delete(absence)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.ABSENCE_REMOVED,
                absence.id,
                command.actor_id,
                absence.user_id,
                {
                    "kind": absence.kind,
                    "startDate": absence.start_date,
                    "endDate": absence.end_date,
                },
            )
        )
        await self._notifications.publish(
            NotificationRequest(
                kind=NotificationKind.ABSENCE_REMOVED,
                params={
                    "absenceKind": absence.kind.value,
                    "startDate": absence.start_date.isoformat(),
                    "endDate": absence.end_date.isoformat(),
                },
                link="/absences",
                actor_id=command.actor_id,
                recipient_ids=(absence.user_id,),
            )
        )
        await self._unit_of_work.commit()
