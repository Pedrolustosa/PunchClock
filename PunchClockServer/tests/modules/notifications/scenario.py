from datetime import datetime

from punch_clock.modules.notifications.application.handlers.get_unread_count_handler import (
    GetUnreadCountHandler,
)
from punch_clock.modules.notifications.application.handlers.list_my_notifications_handler import (
    ListMyNotificationsHandler,
)
from punch_clock.modules.notifications.application.handlers.mark_all_read_handler import (
    MarkAllReadHandler,
)
from punch_clock.modules.notifications.application.handlers.mark_notification_read_handler import (
    MarkNotificationReadHandler,
)
from punch_clock.modules.notifications.application.incomplete_day_checker import (
    IncompleteDayChecker,
)
from punch_clock.modules.notifications.domain.notification import Notification
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.timesheets.application.timesheet_service import TimesheetService
from punch_clock.modules.users.domain.user import User
from tests.fakes import (
    FakeUnitOfWork,
    FixedClock,
    InMemoryAbsenceRepository,
    InMemoryHolidayRepository,
    InMemoryNotificationRepository,
    InMemoryPunchRepository,
    InMemoryScheduleRepository,
    InMemoryUserRepository,
)
from tests.modules.notifications.helpers import NOW
from tests.modules.timesheets.helpers import RECIFE


class NotificationScenario:
    def __init__(
        self,
        users: list[User],
        punches: list[Punch] | None = None,
        notifications: list[Notification] | None = None,
        now: datetime = NOW,
    ) -> None:
        self.users = InMemoryUserRepository(users)
        self.punches = InMemoryPunchRepository(punches)
        self.notifications = InMemoryNotificationRepository(notifications)
        self.unit_of_work = FakeUnitOfWork(self.notifications)
        self.clock = FixedClock(now)

    def checker(self) -> IncompleteDayChecker:
        timesheets = TimesheetService(
            self.users,
            InMemoryScheduleRepository(),
            self.punches,
            self.clock,
            RECIFE,
            InMemoryAbsenceRepository(),
            InMemoryHolidayRepository(),
            None,
        )
        return IncompleteDayChecker(self.notifications, timesheets, self.clock, RECIFE)

    def list_handler(self) -> ListMyNotificationsHandler:
        return ListMyNotificationsHandler(
            self.notifications, self.users, self.checker(), self.unit_of_work
        )

    def count_handler(self) -> GetUnreadCountHandler:
        return GetUnreadCountHandler(self.notifications)

    def read_handler(self) -> MarkNotificationReadHandler:
        return MarkNotificationReadHandler(self.notifications, self.clock, self.unit_of_work)

    def read_all_handler(self) -> MarkAllReadHandler:
        return MarkAllReadHandler(self.notifications, self.clock, self.unit_of_work)
