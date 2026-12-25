from datetime import UTC, date, datetime, time, timedelta
from uuid import uuid4

import pytest

from punch_clock.modules.adjustments.application.commands.cancel_adjustment_command import (
    CancelAdjustmentCommand,
)
from punch_clock.modules.adjustments.application.commands.create_adjustment_command import (
    CreateAdjustmentCommand,
)
from punch_clock.modules.adjustments.application.handlers.cancel_adjustment_handler import (
    CancelAdjustmentHandler,
)
from punch_clock.modules.adjustments.application.handlers.create_adjustment_handler import (
    CreateAdjustmentHandler,
)
from punch_clock.modules.adjustments.application.handlers.get_my_adjustment_handler import (
    GetMyAdjustmentHandler,
)
from punch_clock.modules.adjustments.application.handlers.list_my_adjustments_handler import (
    ListMyAdjustmentsHandler,
)
from punch_clock.modules.adjustments.application.queries.get_my_adjustment_query import (
    GetMyAdjustmentQuery,
)
from punch_clock.modules.adjustments.application.queries.list_my_adjustments_query import (
    ListMyAdjustmentsQuery,
)
from punch_clock.modules.adjustments.domain.adjustment_kind import AdjustmentKind
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.adjustments.domain.exceptions import (
    AdjustmentNotFoundError,
    AdjustmentNotPendingError,
    AdjustmentOutOfWindowError,
    DuplicatePendingAdjustmentError,
    InvalidAdjustmentError,
    TargetPunchNotFoundError,
)
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_type import PunchType
from tests.fakes import (
    FakeAuditLogger,
    FakeMonthLock,
    FakeNotificationPublisher,
    FakeUnitOfWork,
    FixedClock,
    InMemoryAdjustmentRepository,
    InMemoryPunchRepository,
    InMemoryUserRepository,
)
from tests.modules.adjustments.helpers import NOW, make_request
from tests.modules.timesheets.helpers import RECIFE, local_punch

ANA = uuid4()
BIA = uuid4()
DAY = date(2026, 12, 10)
TODAY = date(2026, 12, 23)
WINDOW_DAYS = 30


class Scenario:
    def __init__(self, punches: list[Punch] | None = None) -> None:
        self.punches = InMemoryPunchRepository(punches)
        self.adjustments = InMemoryAdjustmentRepository()
        self.unit_of_work = FakeUnitOfWork()
        self.clock = FixedClock(NOW)
        self.month_lock = FakeMonthLock()
        self.audit = FakeAuditLogger()
        self.notifications = FakeNotificationPublisher()
        self.users = InMemoryUserRepository()

    def create_handler(self) -> CreateAdjustmentHandler:
        return CreateAdjustmentHandler(
            self.adjustments,
            self.punches,
            self.clock,
            RECIFE,
            WINDOW_DAYS,
            self.unit_of_work,
            self.month_lock,
            self.audit,
            self.users,
            self.notifications,
        )

    def cancel_handler(self) -> CancelAdjustmentHandler:
        return CancelAdjustmentHandler(
            self.adjustments, self.punches, self.clock, self.unit_of_work, self.audit
        )

    def list_handler(self) -> ListMyAdjustmentsHandler:
        return ListMyAdjustmentsHandler(self.adjustments, self.punches)

    def get_handler(self) -> GetMyAdjustmentHandler:
        return GetMyAdjustmentHandler(self.adjustments, self.punches)


def incomplete_day(user_id=ANA, day: date = DAY) -> list[Punch]:
    return [
        local_punch(user_id, day, PunchType.ENTRY, 8, 11),
        local_punch(user_id, day, PunchType.LUNCH_START, 12),
        local_punch(user_id, day, PunchType.LUNCH_END, 13),
    ]


def add_command(
    punch_type: PunchType = PunchType.EXIT,
    hour: int = 17,
    minute: int = 0,
    work_date: date = DAY,
    user_id=ANA,
) -> CreateAdjustmentCommand:
    return CreateAdjustmentCommand(
        user_id=user_id,
        kind=AdjustmentKind.ADD,
        work_date=work_date,
        punch_type=punch_type,
        punch_id=None,
        requested_time=time(hour, minute),
        reason="Esqueci de bater a saída",
    )


def target_command(
    kind: AdjustmentKind,
    punch: Punch,
    hour: int | None = None,
    minute: int = 0,
    work_date: date | None = None,
) -> CreateAdjustmentCommand:
    return CreateAdjustmentCommand(
        user_id=ANA,
        kind=kind,
        work_date=work_date or punch.work_date,
        punch_type=None,
        punch_id=punch.id,
        requested_time=time(hour, minute) if hour is not None else None,
        reason="  Horário registrado errado  ",
    )


async def test_creates_add_request_pending_with_single_commit() -> None:
    scenario = Scenario(incomplete_day())

    dto = await scenario.create_handler().handle(add_command())

    stored = next(iter(scenario.adjustments.requests.values()))
    assert scenario.unit_of_work.commits == 1
    assert stored.status == AdjustmentStatus.PENDING
    assert stored.requested_at == datetime(2026, 12, 10, 20, 0, tzinfo=UTC)
    assert stored.created_at == NOW
    assert dto.status == AdjustmentStatus.PENDING
    assert dto.punch_type == PunchType.EXIT
    assert dto.current_punched_at is None


async def test_converts_local_time_to_utc() -> None:
    scenario = Scenario()

    dto = await scenario.create_handler().handle(add_command(PunchType.ENTRY, 8, 11))

    assert dto.requested_at == datetime(2026, 12, 10, 11, 11, tzinfo=UTC)


async def test_creates_change_request_with_target_type_and_current_time() -> None:
    day = incomplete_day()
    scenario = Scenario(day)

    dto = await scenario.create_handler().handle(
        target_command(AdjustmentKind.CHANGE, day[0], 8, 0)
    )

    assert dto.kind == AdjustmentKind.CHANGE
    assert dto.punch_type == PunchType.ENTRY
    assert dto.punch_id == day[0].id
    assert dto.current_punched_at == datetime(2026, 12, 10, 11, 11, tzinfo=UTC)
    assert dto.requested_at == datetime(2026, 12, 10, 11, 0, tzinfo=UTC)
    assert dto.reason == "Horário registrado errado"
    assert scenario.unit_of_work.commits == 1


async def test_creates_remove_request_without_time() -> None:
    day = incomplete_day()
    scenario = Scenario(day)

    dto = await scenario.create_handler().handle(target_command(AdjustmentKind.REMOVE, day[2]))

    assert dto.kind == AdjustmentKind.REMOVE
    assert dto.punch_type == PunchType.LUNCH_END
    assert dto.requested_at is None
    assert dto.current_punched_at == day[2].punched_at


async def test_create_never_changes_punches() -> None:
    day = incomplete_day()
    scenario = Scenario(day)
    before = dict(scenario.punches.punches)

    await scenario.create_handler().handle(target_command(AdjustmentKind.REMOVE, day[2]))

    assert scenario.punches.punches == before


@pytest.mark.parametrize(
    "work_date", [TODAY + timedelta(days=1), TODAY - timedelta(days=WINDOW_DAYS + 1)]
)
async def test_rejects_dates_outside_window(work_date: date) -> None:
    scenario = Scenario()

    with pytest.raises(AdjustmentOutOfWindowError):
        await scenario.create_handler().handle(add_command(PunchType.ENTRY, 8, 0, work_date))

    assert scenario.adjustments.requests == {}


async def test_accepts_window_limit_and_today() -> None:
    scenario = Scenario()
    handler = scenario.create_handler()

    await handler.handle(add_command(PunchType.ENTRY, 8, 0, TODAY - timedelta(days=WINDOW_DAYS)))
    await handler.handle(add_command(PunchType.ENTRY, 14, 59, TODAY))

    assert len(scenario.adjustments.requests) == 2


async def test_rejects_future_time_today() -> None:
    scenario = Scenario()

    with pytest.raises(InvalidAdjustmentError, match="future"):
        await scenario.create_handler().handle(add_command(PunchType.ENTRY, 15, 1, TODAY))


async def test_rejects_punch_of_other_user_or_missing() -> None:
    other = incomplete_day(BIA)
    scenario = Scenario(other)
    handler = scenario.create_handler()

    with pytest.raises(TargetPunchNotFoundError):
        await handler.handle(target_command(AdjustmentKind.REMOVE, other[2]))

    missing = local_punch(ANA, DAY, PunchType.EXIT, 17)
    with pytest.raises(TargetPunchNotFoundError):
        await handler.handle(target_command(AdjustmentKind.REMOVE, missing))


async def test_rejects_punch_from_another_day() -> None:
    day = incomplete_day()
    scenario = Scenario(day)

    with pytest.raises(InvalidAdjustmentError, match="does not belong"):
        await scenario.create_handler().handle(
            target_command(AdjustmentKind.REMOVE, day[2], work_date=DAY - timedelta(days=1))
        )


async def test_rejects_duplicate_pending_and_allows_after_cancel() -> None:
    scenario = Scenario(incomplete_day())
    handler = scenario.create_handler()
    first = await handler.handle(add_command())

    with pytest.raises(DuplicatePendingAdjustmentError):
        await handler.handle(add_command(hour=18))

    await scenario.cancel_handler().handle(
        CancelAdjustmentCommand(user_id=ANA, adjustment_id=first.id)
    )
    second = await handler.handle(add_command(hour=18))

    assert second.status == AdjustmentStatus.PENDING
    assert len(scenario.adjustments.requests) == 2


async def test_rejects_change_and_remove_of_same_pending_punch() -> None:
    day = incomplete_day()
    scenario = Scenario(day)
    handler = scenario.create_handler()
    await handler.handle(target_command(AdjustmentKind.CHANGE, day[2], 13, 30))

    with pytest.raises(DuplicatePendingAdjustmentError):
        await handler.handle(target_command(AdjustmentKind.REMOVE, day[2]))


async def test_inconsistent_day_is_rejected_and_nothing_saved() -> None:
    day = incomplete_day()
    scenario = Scenario(day)
    handler = scenario.create_handler()

    with pytest.raises(InvalidAdjustmentError, match="'Exit' must be later than 'LunchEnd'"):
        await handler.handle(add_command(hour=12, minute=30))
    with pytest.raises(InvalidAdjustmentError, match="only be registered once"):
        await handler.handle(add_command(PunchType.ENTRY, 7))
    with pytest.raises(InvalidAdjustmentError, match="requires a previous 'Entry'"):
        await handler.handle(target_command(AdjustmentKind.REMOVE, day[0]))

    assert scenario.adjustments.requests == {}
    assert scenario.unit_of_work.commits == 0


async def test_owner_cancels_pending_request() -> None:
    scenario = Scenario(incomplete_day())
    created = await scenario.create_handler().handle(add_command())
    scenario.clock.current = NOW + timedelta(minutes=5)

    dto = await scenario.cancel_handler().handle(
        CancelAdjustmentCommand(user_id=ANA, adjustment_id=created.id)
    )

    assert dto.status == AdjustmentStatus.CANCELLED
    assert dto.updated_at == NOW + timedelta(minutes=5)
    assert scenario.adjustments.requests[created.id].status == AdjustmentStatus.CANCELLED
    assert scenario.unit_of_work.commits == 2


async def test_cancel_rejects_not_pending_and_other_user() -> None:
    scenario = Scenario(incomplete_day())
    created = await scenario.create_handler().handle(add_command())
    handler = scenario.cancel_handler()
    await handler.handle(CancelAdjustmentCommand(user_id=ANA, adjustment_id=created.id))

    with pytest.raises(AdjustmentNotPendingError):
        await handler.handle(CancelAdjustmentCommand(user_id=ANA, adjustment_id=created.id))
    with pytest.raises(AdjustmentNotFoundError):
        await handler.handle(CancelAdjustmentCommand(user_id=BIA, adjustment_id=created.id))


async def test_get_is_limited_to_owner() -> None:
    scenario = Scenario(incomplete_day())
    created = await scenario.create_handler().handle(add_command())

    dto = await scenario.get_handler().handle(
        GetMyAdjustmentQuery(user_id=ANA, adjustment_id=created.id)
    )
    assert dto.id == created.id

    with pytest.raises(AdjustmentNotFoundError):
        await scenario.get_handler().handle(
            GetMyAdjustmentQuery(user_id=BIA, adjustment_id=created.id)
        )


async def test_list_filters_orders_paginates_and_batches_punch_lookup() -> None:
    day = incomplete_day()
    scenario = Scenario(day)
    for index in range(25):
        status = AdjustmentStatus.CANCELLED if index % 5 == 0 else AdjustmentStatus.PENDING
        scenario.adjustments.requests.update(
            {
                request.id: request
                for request in [
                    make_request(
                        AdjustmentKind.REMOVE,
                        punch_type=day[index % 3].type,
                        punch_id=day[index % 3].id,
                        user_id=ANA,
                        status=status,
                        created_at=NOW - timedelta(hours=index),
                    )
                ]
            }
        )
    for index in range(3):
        request = make_request(
            AdjustmentKind.ADD,
            punch_type=PunchType.EXIT,
            requested_at=NOW,
            user_id=BIA,
            created_at=NOW + timedelta(hours=index),
        )
        scenario.adjustments.requests[request.id] = request
    handler = scenario.list_handler()

    first = await handler.handle(ListMyAdjustmentsQuery(ANA, None, 1, 10))
    last = await handler.handle(ListMyAdjustmentsQuery(ANA, None, 3, 10))
    cancelled = await handler.handle(ListMyAdjustmentsQuery(ANA, AdjustmentStatus.CANCELLED, 1, 10))

    assert first.total_items == 25
    assert first.total_pages == 3
    assert len(first.items) == 10
    assert len(last.items) == 5
    created = [item.created_at for item in first.items]
    assert created == sorted(created, reverse=True)
    assert created[0] == NOW
    assert all(item.current_punched_at is not None for item in first.items)
    assert {item.current_punched_at for item in first.items} == {punch.punched_at for punch in day}
    assert cancelled.total_items == 5
    assert all(item.status == AdjustmentStatus.CANCELLED for item in cancelled.items)
    assert len(scenario.punches.id_queries) == 3


async def test_list_shows_null_current_time_for_removed_punch() -> None:
    scenario = Scenario()
    orphan = make_request(
        AdjustmentKind.REMOVE, punch_type=PunchType.EXIT, punch_id=uuid4(), user_id=ANA
    )
    scenario.adjustments.requests[orphan.id] = orphan

    page = await scenario.list_handler().handle(ListMyAdjustmentsQuery(ANA, None, 1, 10))

    assert page.items[0].current_punched_at is None
