from datetime import UTC, date
from uuid import uuid4

from punch_clock.modules.holidays.application.commands.import_national_holidays_command import (
    ImportNationalHolidaysCommand,
)
from punch_clock.modules.holidays.application.dtos.import_result_dto import ImportResultDto
from punch_clock.modules.holidays.application.mappers import to_holiday_dto
from punch_clock.modules.holidays.application.ports.holiday_repository import (
    HolidayRepository,
)
from punch_clock.modules.holidays.domain.holiday import Holiday
from punch_clock.modules.holidays.domain.holiday_kind import HolidayKind
from punch_clock.modules.holidays.domain.national_holidays import national_holidays
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.clock import Clock
from punch_clock.shared.month_lock import MonthLock
from punch_clock.shared.unit_of_work import UnitOfWork


class ImportNationalHolidaysHandler:
    def __init__(
        self,
        holidays: HolidayRepository,
        clock: Clock,
        unit_of_work: UnitOfWork,
        month_lock: MonthLock,
        audit: AuditLogger,
    ) -> None:
        self._holidays = holidays
        self._clock = clock
        self._unit_of_work = unit_of_work
        self._month_lock = month_lock
        self._audit = audit

    async def handle(self, command: ImportNationalHolidaysCommand) -> ImportResultDto:
        now = self._clock.now().astimezone(UTC)
        candidates = national_holidays(command.year)
        existing = await self._holidays.existing_dates(
            date(command.year, 1, 1), date(command.year, 12, 31)
        )
        created: list[Holiday] = []
        for day, name in candidates:
            if day in existing or await self._month_lock.is_closed(day):
                continue
            created.append(
                Holiday(
                    id=uuid4(),
                    date=day,
                    name=name,
                    kind=HolidayKind.NATIONAL,
                    created_by=command.actor_id,
                    created_at=now,
                )
            )
        if created:
            await self._holidays.add_many(created)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.HOLIDAY_IMPORTED_NATIONAL,
                None,
                command.actor_id,
                None,
                {
                    "year": command.year,
                    "created": len(created),
                    "skipped": len(candidates) - len(created),
                },
            )
        )
        await self._unit_of_work.commit()
        return ImportResultDto(
            created=len(created),
            skipped=len(candidates) - len(created),
            items=[to_holiday_dto(holiday) for holiday in created],
        )
