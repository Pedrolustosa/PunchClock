from collections.abc import Sequence
from datetime import UTC, date
from zoneinfo import ZoneInfo

from punch_clock.modules.users.application.commands.anonymize_employee_command import (
    AnonymizeEmployeeCommand,
)
from punch_clock.modules.users.application.dtos.anonymization_result_dto import (
    AnonymizationResultDto,
)
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.anonymization import anonymized_name, check_eligibility
from punch_clock.modules.users.domain.exceptions import (
    CannotAnonymizeSelfError,
    UserNotFoundError,
)
from punch_clock.modules.users.domain.user import User
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.clock import Clock
from punch_clock.shared.month_lock import MonthLock
from punch_clock.shared.personal_data import (
    PersonalDataEraser,
    UserActivity,
    UserActivityReader,
)
from punch_clock.shared.unit_of_work import UnitOfWork


def first_day(month: str) -> date:
    year, number = month.split("-")
    return date(int(year), int(number), 1)


class AnonymizeEmployeeHandler:
    def __init__(
        self,
        users: UserRepository,
        activity_readers: Sequence[UserActivityReader],
        month_lock: MonthLock,
        erasers: Sequence[PersonalDataEraser],
        unit_of_work: UnitOfWork,
        audit: AuditLogger,
        clock: Clock,
        time_zone: ZoneInfo,
        min_days: int,
    ) -> None:
        self._users = users
        self._activity_readers = activity_readers
        self._month_lock = month_lock
        self._erasers = erasers
        self._unit_of_work = unit_of_work
        self._audit = audit
        self._clock = clock
        self._time_zone = time_zone
        self._min_days = min_days

    async def handle(self, command: AnonymizeEmployeeCommand) -> AnonymizationResultDto:
        user = await self._users.get_by_id(command.employee_id)
        if user is None:
            raise UserNotFoundError()
        if command.actor_id == user.id:
            raise CannotAnonymizeSelfError()
        retention_overridden = await self._check(user, command)

        tables: dict[str, int] = {}
        name = anonymized_name(user.id)
        for eraser in self._erasers:
            report = await eraser.erase(user.id, name)
            tables[report.table] = tables.get(report.table, 0) + report.rows
        await self._audit.record(
            AuditEvent.of(
                AuditAction.EMPLOYEE_ANONYMIZED,
                user.id,
                command.actor_id,
                user.id,
                {
                    "reasonCode": command.reason.value,
                    "retentionOverridden": retention_overridden,
                    "source": command.source.value,
                    "tables": tables,
                },
            )
        )
        if command.dry_run:
            await self._unit_of_work.rollback()
            anonymized_at = self._clock.now().astimezone(UTC)
        else:
            await self._unit_of_work.commit()
            stored = await self._users.get_by_id(user.id)
            anonymized_at = (
                stored.anonymized_at
                if stored and stored.anonymized_at
                else self._clock.now().astimezone(UTC)
            )
        return AnonymizationResultDto(
            anonymized_at=anonymized_at,
            tables=tables,
            retention_overridden=retention_overridden,
        )

    async def _check(self, user: User, command: AnonymizeEmployeeCommand) -> bool:
        activity = UserActivity.combine(
            [await reader.activity(user.id) for reader in self._activity_readers]
        )
        open_months = [
            month
            for month in sorted(activity.months)
            if not await self._month_lock.is_closed(first_day(month))
        ]
        today = self._clock.now().astimezone(self._time_zone).date()
        return check_eligibility(
            user,
            activity,
            open_months,
            today,
            self._min_days,
            command.reason,
            command.override_retention,
        )
