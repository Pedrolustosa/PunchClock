from datetime import UTC
from uuid import uuid4

from punch_clock.modules.holidays.application.commands.create_holiday_command import (
    CreateHolidayCommand,
)
from punch_clock.modules.holidays.application.dtos.holiday_dto import HolidayDto
from punch_clock.modules.holidays.application.mappers import to_holiday_dto
from punch_clock.modules.holidays.application.ports.holiday_repository import (
    HolidayRepository,
)
from punch_clock.modules.holidays.domain.exceptions import HolidayAlreadyExistsError
from punch_clock.modules.holidays.domain.holiday import Holiday
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.clock import Clock
from punch_clock.shared.month_lock import MonthLock
from punch_clock.shared.unit_of_work import UnitOfWork


class CreateHolidayHandler:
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

    async def handle(self, command: CreateHolidayCommand) -> HolidayDto:
        holiday = Holiday(
            id=uuid4(),
            date=command.day,
            name=command.name,
            kind=command.kind,
            created_by=command.actor_id,
            created_at=self._clock.now().astimezone(UTC),
        )
        await self._month_lock.ensure_open(holiday.date)
        if await self._holidays.exists_on(holiday.date):
            raise HolidayAlreadyExistsError()

        await self._holidays.add(holiday)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.HOLIDAY_CREATED,
                holiday.id,
                command.actor_id,
                None,
                {"date": holiday.date, "name": holiday.name, "kind": holiday.kind},
            )
        )
        await self._unit_of_work.commit()
        return to_holiday_dto(holiday)
