from datetime import UTC, datetime, time, timedelta
from uuid import uuid4

import pytest

from punch_clock.modules.schedules.application.commands.upsert_schedule_command import (
    UpsertScheduleCommand,
)
from punch_clock.modules.schedules.application.handlers.get_employee_schedule_handler import (
    GetEmployeeScheduleHandler,
)
from punch_clock.modules.schedules.application.handlers.get_my_schedule_handler import (
    GetMyScheduleHandler,
)
from punch_clock.modules.schedules.application.handlers.list_schedules_handler import (
    ListSchedulesHandler,
)
from punch_clock.modules.schedules.application.handlers.upsert_schedule_handler import (
    UpsertScheduleHandler,
)
from punch_clock.modules.schedules.application.queries.get_employee_schedule_query import (
    GetEmployeeScheduleQuery,
)
from punch_clock.modules.schedules.application.queries.get_my_schedule_query import (
    GetMyScheduleQuery,
)
from punch_clock.modules.schedules.application.queries.list_schedules_query import (
    ListSchedulesQuery,
)
from punch_clock.modules.schedules.domain.weekday import Weekday
from punch_clock.modules.schedules.domain.work_schedule import WorkSchedule
from punch_clock.modules.users.domain.exceptions import UserNotFoundError
from tests.fakes import (
    FakeAuditLogger,
    FakeNotificationPublisher,
    FakeUnitOfWork,
    FixedClock,
    InMemoryScheduleRepository,
    InMemoryUserRepository,
    make_user,
)

NOW = datetime(2026, 12, 22, 14, 0, tzinfo=UTC)
WEEKDAYS = [Weekday.MONDAY, Weekday.TUESDAY, Weekday.WEDNESDAY, Weekday.THURSDAY, Weekday.FRIDAY]
SIX_DAYS = (*WEEKDAYS, Weekday.SATURDAY)


def saved_schedule(user_id: object) -> WorkSchedule:
    return WorkSchedule(
        user_id=user_id,
        start_time=time(7, 0),
        end_time=time(16, 0),
        lunch_minutes=60,
        tolerance_minutes=5,
        work_days=frozenset(SIX_DAYS),
        updated_at=NOW - timedelta(days=1),
    )


def upsert_command(user_id: object, start: time = time(7, 0)) -> UpsertScheduleCommand:
    return UpsertScheduleCommand(
        user_id=user_id,
        start_time=start,
        end_time=time(16, 0),
        lunch_minutes=60,
        tolerance_minutes=5,
        work_days=(Weekday.SATURDAY, *WEEKDAYS),
    )


async def test_my_schedule_falls_back_to_default() -> None:
    user_id = uuid4()
    handler = GetMyScheduleHandler(InMemoryScheduleRepository())

    result = await handler.handle(GetMyScheduleQuery(user_id=user_id))

    assert result.is_default is True
    assert result.user_id == user_id
    assert result.start_time == time(8, 0)
    assert result.daily_minutes == 480
    assert result.work_days == WEEKDAYS
    assert result.updated_at is None


async def test_my_schedule_returns_saved_schedule() -> None:
    user_id = uuid4()
    handler = GetMyScheduleHandler(InMemoryScheduleRepository([saved_schedule(user_id)]))

    result = await handler.handle(GetMyScheduleQuery(user_id=user_id))

    assert result.is_default is False
    assert result.start_time == time(7, 0)
    assert result.work_days == list(SIX_DAYS)
    assert result.daily_minutes == 480


async def test_schedule_dto_serializes_wall_times_as_hh_mm() -> None:
    handler = GetMyScheduleHandler(InMemoryScheduleRepository())

    result = await handler.handle(GetMyScheduleQuery(user_id=uuid4()))

    dumped = result.model_dump(by_alias=True, mode="json")
    assert dumped["startTime"] == "08:00"
    assert dumped["endTime"] == "17:00"
    assert dumped["isDefault"] is True
    assert dumped["dailyMinutes"] == 480


async def test_upsert_creates_then_updates_single_schedule() -> None:
    user = make_user()
    schedules = InMemoryScheduleRepository()
    clock = FixedClock(NOW)
    unit_of_work = FakeUnitOfWork()
    handler = UpsertScheduleHandler(
        InMemoryUserRepository([user]),
        schedules,
        clock,
        unit_of_work,
        FakeAuditLogger(),
        FakeNotificationPublisher(),
    )

    created = await handler.handle(upsert_command(user.id))
    clock.current = NOW + timedelta(hours=1)
    updated = await handler.handle(upsert_command(user.id, start=time(6, 30)))

    assert list(schedules.schedules) == [user.id]
    stored = schedules.schedules[user.id]
    assert stored.start_time == time(6, 30)
    assert stored.updated_at == NOW + timedelta(hours=1)
    assert created.updated_at == NOW
    assert created.is_default is False
    assert created.work_days == list(SIX_DAYS)
    assert updated.daily_minutes == 510
    assert unit_of_work.commits == 2


async def test_upsert_for_unknown_user_does_not_save() -> None:
    schedules = InMemoryScheduleRepository()
    unit_of_work = FakeUnitOfWork()
    handler = UpsertScheduleHandler(
        InMemoryUserRepository(),
        schedules,
        FixedClock(NOW),
        unit_of_work,
        FakeAuditLogger(),
        FakeNotificationPublisher(),
    )

    with pytest.raises(UserNotFoundError):
        await handler.handle(upsert_command(uuid4()))

    assert schedules.schedules == {}
    assert unit_of_work.commits == 0


async def test_list_schedules_returns_every_user_sorted_by_name() -> None:
    zoe = make_user(email="zoe@punchclock.dev", full_name="Zoe Lima")
    ana = make_user(email="ana@punchclock.dev", full_name="Ana Souza")
    bruno = make_user(email="bruno@punchclock.dev", full_name="bruno Alves")
    handler = ListSchedulesHandler(
        InMemoryUserRepository([zoe, ana, bruno]),
        InMemoryScheduleRepository([saved_schedule(bruno.id)]),
    )

    result = await handler.handle(ListSchedulesQuery())

    assert [item.user.full_name for item in result.items] == [
        "Ana Souza",
        "bruno Alves",
        "Zoe Lima",
    ]
    assert [item.schedule.is_default for item in result.items] == [True, False, True]
    assert result.items[1].user.email == "bruno@punchclock.dev"
    assert result.items[1].schedule.start_time == time(7, 0)
    assert all(item.schedule.user_id == item.user.id for item in result.items)


async def test_employee_schedule_returns_user_and_schedule() -> None:
    user = make_user()
    handler = GetEmployeeScheduleHandler(
        InMemoryUserRepository([user]),
        InMemoryScheduleRepository([saved_schedule(user.id)]),
    )

    result = await handler.handle(GetEmployeeScheduleQuery(user_id=user.id))

    assert result.user.id == user.id
    assert result.schedule.is_default is False


async def test_employee_schedule_for_unknown_user_raises_not_found() -> None:
    handler = GetEmployeeScheduleHandler(InMemoryUserRepository(), InMemoryScheduleRepository())

    with pytest.raises(UserNotFoundError):
        await handler.handle(GetEmployeeScheduleQuery(user_id=uuid4()))


async def test_list_schedules_skips_inactive_users() -> None:
    active = make_user(email="ana@punchclock.dev", full_name="Ana Souza")
    inactive = make_user(email="bia@punchclock.dev", full_name="Bia Lima", is_active=False)
    handler = ListSchedulesHandler(
        InMemoryUserRepository([active, inactive]),
        InMemoryScheduleRepository([saved_schedule(inactive.id)]),
    )

    result = await handler.handle(ListSchedulesQuery())

    assert [item.user.id for item in result.items] == [active.id]


async def test_inactive_employee_schedule_is_still_available() -> None:
    inactive = make_user(email="bia@punchclock.dev", is_active=False)
    handler = GetEmployeeScheduleHandler(
        InMemoryUserRepository([inactive]),
        InMemoryScheduleRepository([saved_schedule(inactive.id)]),
    )

    result = await handler.handle(GetEmployeeScheduleQuery(user_id=inactive.id))

    assert result.schedule.is_default is False
