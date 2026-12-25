from typing import Any

from punch_clock.modules.schedules.application.commands.upsert_schedule_command import (
    UpsertScheduleCommand,
)
from punch_clock.modules.schedules.application.dtos.schedule_dto import ScheduleDto
from punch_clock.modules.schedules.application.mappers import to_schedule_dto
from punch_clock.modules.schedules.application.ports.schedule_repository import (
    ScheduleRepository,
)
from punch_clock.modules.schedules.domain.weekday import Weekday
from punch_clock.modules.schedules.domain.work_schedule import WorkSchedule
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import UserNotFoundError
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.clock import Clock
from punch_clock.shared.notifications import (
    NotificationKind,
    NotificationPublisher,
    NotificationRequest,
)
from punch_clock.shared.unit_of_work import UnitOfWork


def schedule_details(schedule: WorkSchedule) -> dict[str, Any]:
    return {
        "startTime": schedule.start_time,
        "endTime": schedule.end_time,
        "lunchMinutes": schedule.lunch_minutes,
        "toleranceMinutes": schedule.tolerance_minutes,
        "workDays": [day.value for day in Weekday if day in schedule.work_days],
    }


class UpsertScheduleHandler:
    def __init__(
        self,
        users: UserRepository,
        schedules: ScheduleRepository,
        clock: Clock,
        unit_of_work: UnitOfWork,
        audit: AuditLogger,
        notifications: NotificationPublisher,
    ) -> None:
        self._users = users
        self._schedules = schedules
        self._clock = clock
        self._unit_of_work = unit_of_work
        self._audit = audit
        self._notifications = notifications

    async def handle(self, command: UpsertScheduleCommand) -> ScheduleDto:
        if await self._users.get_by_id(command.user_id) is None:
            raise UserNotFoundError()

        previous = await self._schedules.get_by_user_id(command.user_id)
        schedule = WorkSchedule(
            user_id=command.user_id,
            start_time=command.start_time,
            end_time=command.end_time,
            lunch_minutes=command.lunch_minutes,
            tolerance_minutes=command.tolerance_minutes,
            work_days=frozenset(command.work_days),
            updated_at=self._clock.now(),
        )
        await self._schedules.save(schedule)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.SCHEDULE_UPDATED,
                command.user_id,
                command.actor_id,
                command.user_id,
                {
                    "before": schedule_details(previous) if previous else None,
                    "after": schedule_details(schedule),
                },
            )
        )
        await self._notifications.publish(
            NotificationRequest(
                kind=NotificationKind.SCHEDULE_CHANGED,
                params={
                    "startTime": schedule.start_time.strftime("%H:%M"),
                    "endTime": schedule.end_time.strftime("%H:%M"),
                },
                link="/profile",
                actor_id=command.actor_id,
                recipient_ids=(command.user_id,),
            )
        )
        await self._unit_of_work.commit()
        return to_schedule_dto(schedule, is_default=False)
