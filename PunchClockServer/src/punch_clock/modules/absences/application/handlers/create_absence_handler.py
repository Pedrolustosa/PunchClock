from datetime import UTC, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from punch_clock.modules.absences.application.commands.create_absence_command import (
    CreateAbsenceCommand,
)
from punch_clock.modules.absences.application.dtos.absence_dto import AbsenceDto
from punch_clock.modules.absences.application.dtos.absence_employee_dto import (
    AbsenceEmployeeDto,
)
from punch_clock.modules.absences.application.mappers import to_absence_dto
from punch_clock.modules.absences.application.ports.absence_repository import (
    AbsenceRepository,
)
from punch_clock.modules.absences.domain.absence import RANGE_DAYS, Absence
from punch_clock.modules.absences.domain.exceptions import (
    AbsenceOutOfRangeError,
    AbsenceOverlapError,
)
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import UserNotFoundError
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger, free_text_summary
from punch_clock.shared.clock import Clock
from punch_clock.shared.month_lock import MonthLock
from punch_clock.shared.notifications import (
    NotificationKind,
    NotificationPublisher,
    NotificationRequest,
)
from punch_clock.shared.unit_of_work import UnitOfWork


class CreateAbsenceHandler:
    def __init__(
        self,
        users: UserRepository,
        absences: AbsenceRepository,
        clock: Clock,
        time_zone: ZoneInfo,
        unit_of_work: UnitOfWork,
        month_lock: MonthLock,
        audit: AuditLogger,
        notifications: NotificationPublisher,
    ) -> None:
        self._users = users
        self._absences = absences
        self._clock = clock
        self._time_zone = time_zone
        self._unit_of_work = unit_of_work
        self._month_lock = month_lock
        self._audit = audit
        self._notifications = notifications

    async def handle(self, command: CreateAbsenceCommand) -> AbsenceDto:
        user = await self._users.get_by_id(command.user_id)
        if user is None:
            raise UserNotFoundError()

        now = self._clock.now().astimezone(UTC)
        today = now.astimezone(self._time_zone).date()
        earliest = today - timedelta(days=RANGE_DAYS)
        latest = today + timedelta(days=RANGE_DAYS)
        if not earliest <= command.start_date <= latest:
            raise AbsenceOutOfRangeError(earliest, latest)

        absence = Absence(
            id=uuid4(),
            user_id=user.id,
            kind=command.kind,
            start_date=command.start_date,
            end_date=command.end_date,
            note=command.note,
            created_by=command.actor_id,
            created_at=now,
        )
        await self._month_lock.ensure_period_open(absence.start_date, absence.end_date)
        if await self._absences.exists_overlap(user.id, absence.start_date, absence.end_date):
            raise AbsenceOverlapError()

        await self._absences.add(absence)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.ABSENCE_CREATED,
                absence.id,
                command.actor_id,
                user.id,
                {
                    "kind": absence.kind,
                    "startDate": absence.start_date,
                    "endDate": absence.end_date,
                    **free_text_summary(absence.note),
                },
            )
        )
        await self._notifications.publish(
            NotificationRequest(
                kind=NotificationKind.ABSENCE_REGISTERED,
                params={
                    "absenceKind": absence.kind.value,
                    "startDate": absence.start_date.isoformat(),
                    "endDate": absence.end_date.isoformat(),
                },
                link="/absences",
                actor_id=command.actor_id,
                recipient_ids=(user.id,),
            )
        )
        await self._unit_of_work.commit()
        return to_absence_dto(
            absence,
            AbsenceEmployeeDto(id=user.id, full_name=user.full_name, email=user.email),
        )
