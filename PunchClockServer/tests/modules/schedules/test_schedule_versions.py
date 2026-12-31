from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError

from punch_clock.modules.schedules.application.commands.upsert_schedule_command import (
    UpsertScheduleCommand,
)
from punch_clock.modules.schedules.application.handlers.get_employee_schedule_handler import (
    GetEmployeeScheduleHandler,
)
from punch_clock.modules.schedules.application.handlers.get_my_schedule_handler import (
    GetMyScheduleHandler,
)
from punch_clock.modules.schedules.application.handlers.get_schedule_history_handler import (
    GetScheduleHistoryHandler,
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
from punch_clock.modules.schedules.application.queries.get_schedule_history_query import (
    GetScheduleHistoryQuery,
)
from punch_clock.modules.schedules.application.queries.list_schedules_query import (
    ListSchedulesQuery,
)
from punch_clock.modules.schedules.application.requests.upsert_schedule_request import (
    UpsertScheduleRequest,
)
from punch_clock.modules.schedules.application.schedule_book import ScheduleBook
from punch_clock.modules.schedules.application.schedule_provider import ScheduleProvider
from punch_clock.modules.schedules.domain.default_schedule import default_schedule
from punch_clock.modules.schedules.domain.exceptions import EffectiveDateTooFarError
from punch_clock.modules.schedules.domain.schedule_history import (
    affected_past_months,
    upcoming_version,
)
from punch_clock.modules.schedules.domain.schedule_resolver import resolve_schedule_for_date
from punch_clock.modules.schedules.domain.weekday import Weekday
from punch_clock.modules.schedules.domain.work_schedule import EPOCH, WorkSchedule
from punch_clock.modules.users.domain.exceptions import UserNotFoundError
from punch_clock.shared.audit import AuditAction
from punch_clock.shared.month_lock import MonthClosedError
from punch_clock.shared.notifications import NotificationKind
from tests.fakes import (
    FakeAuditLogger,
    FakeMonthLock,
    FakeNotificationPublisher,
    FakeUnitOfWork,
    FixedClock,
    InMemoryScheduleRepository,
    InMemoryUserRepository,
    make_user,
)
from tests.modules.audit.helpers import only_event
from tests.modules.timesheets.helpers import RECIFE

NOW = datetime(2026, 12, 24, 15, 0, tzinfo=UTC)
TODAY = date(2026, 12, 24)
WEEKDAYS = (Weekday.MONDAY, Weekday.TUESDAY, Weekday.WEDNESDAY, Weekday.THURSDAY, Weekday.FRIDAY)
ANA = make_user(email="ana@punchclock.dev", full_name="Ana Souza")
ADMIN = make_user(email="admin@punchclock.dev", full_name="Administrator")


def version(effective_from: date, start: time = time(8, 0), end: time = time(17, 0)):
    return WorkSchedule(
        user_id=ANA.id,
        start_time=start,
        end_time=end,
        lunch_minutes=60,
        tolerance_minutes=10,
        work_days=frozenset(WEEKDAYS),
        updated_at=NOW,
        effective_from=effective_from,
    )


def command(effective_from: date | None = None, end: time = time(15, 0)) -> UpsertScheduleCommand:
    return UpsertScheduleCommand(
        user_id=ANA.id,
        start_time=time(8, 0),
        end_time=end,
        lunch_minutes=60,
        tolerance_minutes=10,
        work_days=WEEKDAYS,
        actor_id=ADMIN.id,
        effective_from=effective_from,
    )


class Scenario:
    def __init__(self, versions: list[WorkSchedule] | None = None, *closed: str) -> None:
        self.schedules = InMemoryScheduleRepository(versions)
        self.audit = FakeAuditLogger()
        self.notifications = FakeNotificationPublisher()
        self.unit_of_work = FakeUnitOfWork()
        self.lock = FakeMonthLock(*closed)

    def upsert(self) -> UpsertScheduleHandler:
        return UpsertScheduleHandler(
            InMemoryUserRepository([ADMIN, ANA]),
            self.schedules,
            FixedClock(NOW),
            self.unit_of_work,
            self.audit,
            self.notifications,
            month_lock=self.lock,
            time_zone=RECIFE,
        )

    def stored(self) -> list[tuple[date, time]]:
        return [
            (item.effective_from, item.end_time)
            for item in sorted(self.schedules.versions.values(), key=lambda v: v.effective_from)
        ]


JAN = version(date(2026, 1, 1), end=time(16, 0))
JUN = version(date(2026, 6, 15), end=time(15, 0))
MAR = version(date(2026, 3, 1), end=time(14, 0))


@pytest.mark.parametrize(
    ("versions", "day", "expected"),
    [
        ([], TODAY, None),
        ([JAN], date(2025, 12, 31), JAN),
        ([JAN], date(2026, 1, 1), JAN),
        ([JAN, JUN], date(2026, 6, 14), JAN),
        ([JAN, JUN], date(2026, 6, 15), JUN),
        ([JUN, JAN], date(2027, 1, 1), JUN),
        ([JUN, MAR, JAN], date(2026, 3, 31), MAR),
        ([JUN, MAR, JAN], date(2020, 1, 1), JAN),
    ],
)
def test_resolve_schedule_for_date(versions, day, expected) -> None:
    assert resolve_schedule_for_date(versions, day) == expected


def test_book_falls_back_to_default_and_splits_month_segments() -> None:
    book = ScheduleBook.of([JUN, JAN])
    other = uuid4()

    assert book.on(other, TODAY) == default_schedule(other)
    assert book.segments(ANA.id, date(2026, 6, 1), date(2026, 6, 30)) == [
        (date(2026, 6, 1), JAN),
        (date(2026, 6, 15), JUN),
    ]
    assert book.segments(ANA.id, date(2026, 7, 1), date(2026, 7, 31)) == [(date(2026, 7, 1), JUN)]


async def test_provider_loads_many_users_in_one_batch_query() -> None:
    bruno = uuid4()
    repository = InMemoryScheduleRepository([JAN, JUN, replace(JAN, user_id=bruno)])

    book = await ScheduleProvider(repository).schedules_for_range(
        [ANA.id, bruno, uuid4()], date(2026, 7, 1), date(2026, 7, 31)
    )

    assert repository.batch_queries == 1
    assert book.on(ANA.id, date(2026, 7, 10)) == JUN
    assert book.on(bruno, date(2026, 7, 10)).user_id == bruno
    assert book.versions[ANA.id] == (JUN,)


@pytest.mark.parametrize(
    ("effective_from", "others", "expected"),
    [
        (TODAY, [], []),
        (TODAY + timedelta(days=10), [], []),
        (date(2026, 12, 2), [], ["2026-12"]),
        (date(2026, 10, 20), [], ["2026-10", "2026-11", "2026-12"]),
        (date(2026, 10, 20), [version(date(2026, 11, 5))], ["2026-10", "2026-11"]),
        (date(2026, 10, 20), [version(date(2026, 11, 1))], ["2026-10"]),
        (date(2026, 10, 20), [version(EPOCH)], ["2026-10", "2026-11", "2026-12"]),
    ],
)
def test_affected_past_months(effective_from, others, expected) -> None:
    assert affected_past_months(others, effective_from, TODAY) == expected


def test_upcoming_is_the_nearest_future_version() -> None:
    later = version(date(2027, 3, 1))
    sooner = version(date(2027, 1, 10))

    assert upcoming_version([JAN, later, sooner], TODAY) == sooner
    assert upcoming_version([JAN, version(TODAY)], TODAY) is None


async def test_first_write_creates_base_version_and_today_version() -> None:
    scenario = Scenario()

    response = await scenario.upsert().handle(command())

    base = scenario.schedules.versions[(ANA.id, EPOCH)]
    assert scenario.stored() == [(EPOCH, time(17, 0)), (TODAY, time(15, 0))]
    assert replace(base, updated_at=None) == replace(default_schedule(ANA.id), updated_at=None)
    assert response.effective_from == TODAY
    assert response.affected_past_months == []
    assert scenario.unit_of_work.commits == 1


async def test_existing_user_keeps_base_and_gains_a_version() -> None:
    scenario = Scenario([version(EPOCH)])

    await scenario.upsert().handle(command(TODAY + timedelta(days=7)))

    assert scenario.stored() == [(EPOCH, time(17, 0)), (date(2026, 12, 31), time(15, 0))]


async def test_same_date_rewrites_the_version_in_place() -> None:
    scenario = Scenario([version(EPOCH)])

    await scenario.upsert().handle(command(date(2026, 12, 1), end=time(15, 0)))
    response = await scenario.upsert().handle(command(date(2026, 12, 1), end=time(16, 0)))

    assert scenario.stored() == [(EPOCH, time(17, 0)), (date(2026, 12, 1), time(16, 0))]
    assert response.affected_past_months == ["2026-12"]
    second = scenario.audit.events[-1]
    assert second.details["before"]["endTime"] == time(15, 0)


async def test_retroactive_write_reports_affected_months_and_audits_date() -> None:
    scenario = Scenario([version(EPOCH)], "2026-09")

    response = await scenario.upsert().handle(command(date(2026, 10, 20)))

    assert response.affected_past_months == ["2026-10", "2026-11", "2026-12"]
    event = only_event(scenario.audit, AuditAction.SCHEDULE_UPDATED)
    assert event.details["effectiveFrom"] == "2026-10-20"
    assert event.details["before"]["endTime"] == time(17, 0)
    assert event.details["after"]["endTime"] == time(15, 0)
    assert scenario.unit_of_work.commits == 1


@pytest.mark.parametrize("effective_from", [date(2026, 11, 30), date(2026, 11, 1)])
async def test_date_inside_or_before_a_closed_month_is_refused(effective_from) -> None:
    scenario = Scenario([version(EPOCH)], "2026-11")

    with pytest.raises(MonthClosedError):
        await scenario.upsert().handle(command(effective_from))

    assert scenario.stored() == [(EPOCH, time(17, 0))]
    assert scenario.audit.events == []
    assert scenario.notifications.requests == []
    assert scenario.unit_of_work.commits == 0


async def test_today_and_future_writes_ignore_older_closed_months() -> None:
    scenario = Scenario([version(EPOCH)], "2026-11")

    await scenario.upsert().handle(command())
    await scenario.upsert().handle(command(date(2027, 2, 1)))

    assert [item[0] for item in scenario.stored()] == [EPOCH, TODAY, date(2027, 2, 1)]


async def test_date_more_than_366_days_ahead_is_refused() -> None:
    scenario = Scenario()

    await scenario.upsert().handle(command(TODAY + timedelta(days=366)))
    with pytest.raises(EffectiveDateTooFarError) as error:
        await scenario.upsert().handle(command(TODAY + timedelta(days=367)))

    assert error.value.field == "effectiveFrom"
    assert scenario.unit_of_work.commits == 1


@pytest.mark.parametrize("effective_from", ["2000-01-01", "1999-12-31"])
def test_request_rejects_dates_before_minimum(effective_from) -> None:
    payload = {
        "startTime": "08:00",
        "endTime": "17:00",
        "lunchMinutes": 60,
        "toleranceMinutes": 10,
        "workDays": ["Monday"],
    }

    accepted = UpsertScheduleRequest.model_validate({**payload, "effectiveFrom": "2000-01-02"})
    assert accepted.effective_from == date(2000, 1, 2)
    assert UpsertScheduleRequest.model_validate(payload).effective_from is None
    with pytest.raises(ValidationError):
        UpsertScheduleRequest.model_validate({**payload, "effectiveFrom": effective_from})


async def test_notification_mentions_future_date_only() -> None:
    scenario = Scenario([version(EPOCH)])

    await scenario.upsert().handle(command())
    await scenario.upsert().handle(command(date(2027, 1, 4)))

    today_note, future_note = scenario.notifications.requests
    assert today_note.kind == future_note.kind == NotificationKind.SCHEDULE_CHANGED
    assert today_note.params == {"startTime": "08:00", "endTime": "15:00"}
    assert future_note.params == {
        "startTime": "08:00",
        "endTime": "15:00",
        "effectiveFrom": "2027-01-04",
    }
    assert future_note.recipient_ids == (ANA.id,)


async def test_unknown_user_writes_nothing() -> None:
    scenario = Scenario()

    with pytest.raises(UserNotFoundError):
        await scenario.upsert().handle(replace(command(), user_id=uuid4()))

    assert scenario.schedules.versions == {}
    assert scenario.unit_of_work.commits == 0


async def test_reads_return_version_in_effect_today_with_upcoming() -> None:
    future = version(date(2027, 1, 4), end=time(15, 0))
    repository = InMemoryScheduleRepository(
        [version(EPOCH), version(TODAY, end=time(16, 0)), future]
    )
    clock = FixedClock(NOW)

    mine = await GetMyScheduleHandler(repository, clock=clock, time_zone=RECIFE).handle(
        GetMyScheduleQuery(user_id=ANA.id)
    )
    employee = await GetEmployeeScheduleHandler(
        InMemoryUserRepository([ANA]), repository, clock=clock, time_zone=RECIFE
    ).handle(GetEmployeeScheduleQuery(user_id=ANA.id))
    listed = await ListSchedulesHandler(
        InMemoryUserRepository([ANA]), repository, clock=clock, time_zone=RECIFE
    ).handle(ListSchedulesQuery())

    for result in (mine, employee.schedule, listed.items[0].schedule):
        assert result.end_time == time(16, 0)
        assert result.effective_from == TODAY
        assert result.is_default is False
        assert result.upcoming is not None
        assert result.upcoming.effective_from == date(2027, 1, 4)
        assert result.upcoming.end_time == time(15, 0)
    assert repository.batch_queries == 1


async def test_default_read_has_no_effective_date() -> None:
    result = await GetMyScheduleHandler(InMemoryScheduleRepository()).handle(
        GetMyScheduleQuery(user_id=ANA.id)
    )

    assert result.is_default is True
    assert result.effective_from is None
    assert result.upcoming is None
    assert "effectiveFrom" in result.model_dump(by_alias=True)


async def test_history_lists_versions_newest_first() -> None:
    repository = InMemoryScheduleRepository([JAN, version(EPOCH), JUN])
    handler = GetScheduleHistoryHandler(InMemoryUserRepository([ANA]), repository)

    result = await handler.handle(GetScheduleHistoryQuery(user_id=ANA.id))

    assert [item.effective_from for item in result.items] == [
        date(2026, 6, 15),
        date(2026, 1, 1),
        EPOCH,
    ]
    assert result.items[0].daily_minutes == 360
    assert result.model_dump(by_alias=True, mode="json")["items"][0]["effectiveFrom"] == (
        "2026-06-15"
    )


async def test_history_of_unknown_user_is_not_found() -> None:
    handler = GetScheduleHistoryHandler(InMemoryUserRepository([]), InMemoryScheduleRepository())

    with pytest.raises(UserNotFoundError):
        await handler.handle(GetScheduleHistoryQuery(user_id=uuid4()))


async def test_history_without_versions_is_empty() -> None:
    handler = GetScheduleHistoryHandler(InMemoryUserRepository([ANA]), InMemoryScheduleRepository())

    result = await handler.handle(GetScheduleHistoryQuery(user_id=ANA.id))

    assert result.items == []
