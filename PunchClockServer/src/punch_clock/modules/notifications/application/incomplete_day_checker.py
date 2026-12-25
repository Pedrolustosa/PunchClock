from datetime import UTC, date, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from punch_clock.modules.notifications.application.ports.notification_repository import (
    NotificationRepository,
)
from punch_clock.modules.notifications.application.ports.timesheet_assembler import (
    TimesheetAssembler,
)
from punch_clock.modules.notifications.domain.notification import Notification
from punch_clock.modules.timesheets.domain.month_period import MonthPeriod
from punch_clock.modules.users.domain.user import User
from punch_clock.shared.clock import Clock
from punch_clock.shared.notifications import NotificationKind

LOOKBACK_DAYS = 3


def dedupe_key_of(day: date) -> str:
    return f"{NotificationKind.INCOMPLETE_DAY}:{day.isoformat()}"


class IncompleteDayChecker:
    def __init__(
        self,
        notifications: NotificationRepository,
        timesheets: TimesheetAssembler,
        clock: Clock,
        time_zone: ZoneInfo,
    ) -> None:
        self._notifications = notifications
        self._timesheets = timesheets
        self._clock = clock
        self._time_zone = time_zone

    async def check(self, user: User) -> int:
        if not user.is_active:
            return 0
        now = self._clock.now().astimezone(UTC)
        today = now.astimezone(self._time_zone).date()
        window = [today - timedelta(days=offset) for offset in range(LOOKBACK_DAYS, 0, -1)]

        incomplete: list[date] = []
        for period in sorted({MonthPeriod.containing(day) for day in window}, key=str):
            timesheet = await self._timesheets.assemble_timesheet(user, period, None)
            incomplete += [day.date for day in timesheet.days if day.is_incomplete]
        incomplete = [day for day in incomplete if day in window]
        if not incomplete:
            return 0

        existing = await self._notifications.existing_dedupe_keys(
            user.id, [dedupe_key_of(day) for day in incomplete]
        )
        created = [
            Notification(
                id=uuid4(),
                user_id=user.id,
                kind=NotificationKind.INCOMPLETE_DAY,
                params={"date": day.isoformat()},
                link=f"/adjustments/new?date={day.isoformat()}",
                created_at=now,
                dedupe_key=dedupe_key_of(day),
            )
            for day in incomplete
            if dedupe_key_of(day) not in existing
        ]
        if created:
            await self._notifications.add_many(created)
        return len(created)
