from datetime import UTC, date, timedelta, tzinfo
from typing import Any

from punch_clock.modules.schedules.application.commands.upsert_schedule_command import (
    UpsertScheduleCommand,
)
from punch_clock.modules.schedules.application.mappers import to_schedule_dto
from punch_clock.modules.schedules.application.ports.schedule_repository import (
    ScheduleRepository,
)
from punch_clock.modules.schedules.application.responses.upsert_schedule_response import (
    UpsertScheduleResponse,
)
from punch_clock.modules.schedules.domain.exceptions import EffectiveDateTooFarError
from punch_clock.modules.schedules.domain.schedule_history import affected_past_months
from punch_clock.modules.schedules.domain.schedule_resolver import resolve_schedule_for_date
from punch_clock.modules.schedules.domain.weekday import Weekday
from punch_clock.modules.schedules.domain.work_schedule import MAX_DAYS_AHEAD, WorkSchedule
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import UserNotFoundError
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.clock import Clock
from punch_clock.shared.month_lock import MonthLock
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


def notification_params(schedule: WorkSchedule, today: date) -> dict[str, str]:
    params = {
        "startTime": schedule.start_time.strftime("%H:%M"),
        "endTime": schedule.end_time.strftime("%H:%M"),
    }
    if schedule.effective_from != today:
        params["effectiveFrom"] = schedule.effective_from.isoformat()
    return params


class UpsertScheduleHandler:
    def __init__(
        self,
        users: UserRepository,
        schedules: ScheduleRepository,
        clock: Clock,
        unit_of_work: UnitOfWork,
        audit: AuditLogger,
        notifications: NotificationPublisher,
        *,
        month_lock: MonthLock | None = None,
        time_zone: tzinfo = UTC,
    ) -> None:
        self._users = users
        self._schedules = schedules
        self._clock = clock
        self._unit_of_work = unit_of_work
        self._audit = audit
        self._notifications = notifications
        self._month_lock = month_lock
        self._time_zone = time_zone

    async def handle(self, command: UpsertScheduleCommand) -> UpsertScheduleResponse:
        if await self._users.get_by_id(command.user_id) is None:
            raise UserNotFoundError()

        now = self._clock.now()
        today = now.astimezone(self._time_zone).date()
        effective_from = command.effective_from or today
        if effective_from > today + timedelta(days=MAX_DAYS_AHEAD):
            raise EffectiveDateTooFarError(MAX_DAYS_AHEAD)
        if self._month_lock is not None:
            await self._month_lock.ensure_period_open(effective_from, max(effective_from, today))

        versions = await self._schedules.list_versions(command.user_id)
        previous = resolve_schedule_for_date(versions, effective_from)
        if not versions:
            await self._schedules.ensure_base_version(command.user_id, now)
        schedule = WorkSchedule(
            user_id=command.user_id,
            start_time=command.start_time,
            end_time=command.end_time,
            lunch_minutes=command.lunch_minutes,
            tolerance_minutes=command.tolerance_minutes,
            work_days=frozenset(command.work_days),
            updated_at=now,
            effective_from=effective_from,
        )
        await self._schedules.upsert_version(schedule)
        others = [version for version in versions if version.effective_from != effective_from]
        affected = affected_past_months(others, effective_from, today)

        await self._audit.record(
            AuditEvent.of(
                AuditAction.SCHEDULE_UPDATED,
                command.user_id,
                command.actor_id,
                command.user_id,
                {
                    "effectiveFrom": effective_from.isoformat(),
                    "before": schedule_details(previous) if previous else None,
                    "after": schedule_details(schedule),
                },
            )
        )
        await self._notifications.publish(
            NotificationRequest(
                kind=NotificationKind.SCHEDULE_CHANGED,
                params=notification_params(schedule, today),
                link="/profile",
                actor_id=command.actor_id,
                recipient_ids=(command.user_id,),
            )
        )
        await self._unit_of_work.commit()
        dto = to_schedule_dto(schedule, is_default=False)
        return UpsertScheduleResponse(**dto.model_dump(), affected_past_months=affected)
