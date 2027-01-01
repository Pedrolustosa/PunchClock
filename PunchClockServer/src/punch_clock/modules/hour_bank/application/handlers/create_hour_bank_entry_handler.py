from datetime import UTC
from uuid import uuid4
from zoneinfo import ZoneInfo

from punch_clock.modules.hour_bank.application.commands.create_hour_bank_entry_command import (
    CreateHourBankEntryCommand,
)
from punch_clock.modules.hour_bank.application.dtos.hour_bank_entry_dto import HourBankEntryDto
from punch_clock.modules.hour_bank.application.mappers import to_hour_bank_entry_dto
from punch_clock.modules.hour_bank.application.ports.hour_bank_entry_repository import (
    HourBankEntryRepository,
)
from punch_clock.modules.hour_bank.domain.exceptions import FutureEntryDateError
from punch_clock.modules.hour_bank.domain.hour_bank_entry import HourBankEntry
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


class CreateHourBankEntryHandler:
    def __init__(
        self,
        users: UserRepository,
        entries: HourBankEntryRepository,
        clock: Clock,
        time_zone: ZoneInfo,
        unit_of_work: UnitOfWork,
        month_lock: MonthLock,
        audit: AuditLogger,
        notifications: NotificationPublisher,
    ) -> None:
        self._users = users
        self._entries = entries
        self._clock = clock
        self._time_zone = time_zone
        self._unit_of_work = unit_of_work
        self._month_lock = month_lock
        self._audit = audit
        self._notifications = notifications

    async def handle(self, command: CreateHourBankEntryCommand) -> HourBankEntryDto:
        user = await self._users.get_by_id(command.user_id)
        if user is None:
            raise UserNotFoundError()

        now = self._clock.now().astimezone(UTC)
        if command.work_date > now.astimezone(self._time_zone).date():
            raise FutureEntryDateError()
        await self._month_lock.ensure_open(command.work_date)

        entry = HourBankEntry(
            id=uuid4(),
            user_id=user.id,
            work_date=command.work_date,
            kind=command.kind,
            seconds=command.minutes * 60,
            reason=command.reason.strip(),
            created_by=command.actor_id,
            created_at=now,
        )
        await self._entries.add(entry)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.HOUR_BANK_ENTRY_CREATED,
                entry.id,
                command.actor_id,
                user.id,
                {
                    "kind": entry.kind,
                    "minutes": command.minutes,
                    "workDate": entry.work_date,
                    **free_text_summary(entry.reason),
                },
            )
        )
        await self._notifications.publish(
            NotificationRequest(
                kind=NotificationKind.HOUR_BANK_ENTRY_REGISTERED,
                params={
                    "entryKind": entry.kind.value,
                    "minutes": command.minutes,
                    "workDate": entry.work_date.isoformat(),
                },
                link="/hour-bank",
                actor_id=command.actor_id,
                recipient_ids=(user.id,),
            )
        )
        await self._unit_of_work.commit()

        actor = await self._users.get_by_id(command.actor_id)
        return to_hour_bank_entry_dto(entry, actor.full_name if actor else None)
