from datetime import date

from punch_clock.modules.adjustments.application.handlers.approve_adjustment_handler import (
    ApproveAdjustmentHandler,
)
from punch_clock.modules.adjustments.application.handlers.get_adjustment_detail_handler import (
    GetAdjustmentDetailHandler,
)
from punch_clock.modules.adjustments.application.handlers.get_pending_count_handler import (
    GetPendingCountHandler,
)
from punch_clock.modules.adjustments.application.handlers.list_all_adjustments_handler import (
    ListAllAdjustmentsHandler,
)
from punch_clock.modules.adjustments.application.handlers.reject_adjustment_handler import (
    RejectAdjustmentHandler,
)
from punch_clock.modules.adjustments.domain.adjustment_kind import AdjustmentKind
from punch_clock.modules.adjustments.domain.adjustment_request import AdjustmentRequest
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.users.domain.user_role import UserRole
from tests.fakes import (
    FakeAuditLogger,
    FakeMonthLock,
    FakeNotificationPublisher,
    FakePunchCorrector,
    FakeTeamAccess,
    FakeUnitOfWork,
    FixedClock,
    InMemoryAdjustmentRepository,
    InMemoryPunchRepository,
    InMemoryUserRepository,
    make_user,
)
from tests.modules.adjustments.helpers import DAY, NOW, at, make_request
from tests.modules.timesheets.helpers import local_punch

ADMIN = make_user(email="admin@punchclock.dev", full_name="Alice Admin", roles=(UserRole.ADMIN,))
ANA = make_user(email="ana@punchclock.dev", full_name="Ana Souza")
BRUNO = make_user(email="bruno_100%@punchclock.dev", full_name="Bruno Lima")


def partial_day(user_id=ANA.id, day: date = DAY) -> list[Punch]:
    return [
        local_punch(user_id, day, PunchType.ENTRY, 8),
        local_punch(user_id, day, PunchType.LUNCH_START, 12),
        local_punch(user_id, day, PunchType.LUNCH_END, 13),
    ]


def add_exit(user_id=ANA.id, hour: int = 17, **kwargs: object) -> AdjustmentRequest:
    return make_request(
        AdjustmentKind.ADD,
        punch_type=PunchType.EXIT,
        requested_at=at(hour),
        user_id=user_id,
        **kwargs,
    )


def change_of(punch: Punch, hour: int, minute: int = 0) -> AdjustmentRequest:
    return make_request(
        AdjustmentKind.CHANGE,
        punch_type=punch.type,
        punch_id=punch.id,
        requested_at=at(hour, minute, punch.work_date),
        user_id=punch.user_id,
        work_date=punch.work_date,
    )


def removal_of(punch: Punch) -> AdjustmentRequest:
    return make_request(
        AdjustmentKind.REMOVE,
        punch_type=punch.type,
        punch_id=punch.id,
        user_id=punch.user_id,
        work_date=punch.work_date,
    )


class DecisionScenario:
    def __init__(
        self,
        punches: list[Punch] | None = None,
        requests: list[AdjustmentRequest] | None = None,
    ) -> None:
        self.users = InMemoryUserRepository([ADMIN, ANA, BRUNO])
        self.punches = InMemoryPunchRepository(punches)
        self.adjustments = InMemoryAdjustmentRepository(requests, self.users)
        self.corrector = FakePunchCorrector(self.punches)
        self.unit_of_work = FakeUnitOfWork(self.adjustments, self.punches)
        self.clock = FixedClock(NOW)
        self.month_lock = FakeMonthLock()
        self.audit = FakeAuditLogger()
        self.notifications = FakeNotificationPublisher()

    def approve_handler(self) -> ApproveAdjustmentHandler:
        return ApproveAdjustmentHandler(
            self.adjustments,
            self.punches,
            self.corrector,
            self.users,
            self.clock,
            self.unit_of_work,
            self.month_lock,
            self.audit,
            FakeTeamAccess(self.users),
            self.notifications,
        )

    def reject_handler(self) -> RejectAdjustmentHandler:
        return RejectAdjustmentHandler(
            self.adjustments,
            self.punches,
            self.users,
            self.clock,
            self.unit_of_work,
            self.month_lock,
            self.audit,
            FakeTeamAccess(self.users),
            self.notifications,
        )

    def detail_handler(self) -> GetAdjustmentDetailHandler:
        return GetAdjustmentDetailHandler(
            self.adjustments, self.punches, self.users, FakeTeamAccess(self.users)
        )

    def list_handler(self) -> ListAllAdjustmentsHandler:
        return ListAllAdjustmentsHandler(
            self.adjustments, self.punches, self.users, FakeTeamAccess(self.users)
        )

    def count_handler(self) -> GetPendingCountHandler:
        return GetPendingCountHandler(self.adjustments, FakeTeamAccess(self.users))
