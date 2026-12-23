from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from punch_clock.modules.punches.application.handlers.get_today_punches_handler import (
    GetTodayPunchesHandler,
)
from punch_clock.modules.punches.application.queries.get_today_punches_query import (
    GetTodayPunchesQuery,
)
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_type import PunchType
from tests.fakes import FixedClock, InMemoryPunchRepository

RECIFE = ZoneInfo("America/Recife")
NOW = datetime(2026, 12, 17, 18, 0, tzinfo=UTC)
TODAY = date(2026, 12, 17)


def make_punch(
    user_id: UUID, punch_type: PunchType, punched_at: datetime, work_date: date
) -> Punch:
    return Punch(
        id=uuid4(),
        user_id=user_id,
        type=punch_type,
        punched_at=punched_at,
        work_date=work_date,
    )


async def test_returns_only_user_punches_of_today_in_chronological_order() -> None:
    user_id = uuid4()
    lunch_start = make_punch(user_id, PunchType.LUNCH_START, NOW - timedelta(hours=3), TODAY)
    entry = make_punch(user_id, PunchType.ENTRY, NOW - timedelta(hours=7), TODAY)
    yesterday = make_punch(user_id, PunchType.EXIT, NOW - timedelta(days=1), TODAY - timedelta(1))
    other_user = make_punch(uuid4(), PunchType.ENTRY, NOW - timedelta(hours=5), TODAY)
    punches = InMemoryPunchRepository([lunch_start, yesterday, other_user, entry])
    handler = GetTodayPunchesHandler(punches, FixedClock(NOW), RECIFE)

    response = await handler.handle(GetTodayPunchesQuery(user_id=user_id))

    assert response.work_date == TODAY
    assert [punch.id for punch in response.punches] == [entry.id, lunch_start.id]
    assert response.allowed_types == [PunchType.LUNCH_END]


async def test_allowed_types_follow_last_punch() -> None:
    user_id = uuid4()
    entry = make_punch(user_id, PunchType.ENTRY, NOW - timedelta(hours=2), TODAY)
    handler = GetTodayPunchesHandler(InMemoryPunchRepository([entry]), FixedClock(NOW), RECIFE)

    response = await handler.handle(GetTodayPunchesQuery(user_id=user_id))

    assert response.allowed_types == [PunchType.LUNCH_START, PunchType.EXIT]


async def test_user_without_punches_can_only_register_entry() -> None:
    handler = GetTodayPunchesHandler(InMemoryPunchRepository(), FixedClock(NOW), RECIFE)

    response = await handler.handle(GetTodayPunchesQuery(user_id=uuid4()))

    assert response.punches == []
    assert response.allowed_types == [PunchType.ENTRY]


async def test_today_is_resolved_in_work_time_zone() -> None:
    user_id = uuid4()
    late = datetime(2026, 12, 18, 1, 30, tzinfo=UTC)
    entry = make_punch(user_id, PunchType.ENTRY, late - timedelta(hours=10), TODAY)
    handler = GetTodayPunchesHandler(InMemoryPunchRepository([entry]), FixedClock(late), RECIFE)

    response = await handler.handle(GetTodayPunchesQuery(user_id=user_id))

    assert response.work_date == TODAY
    assert [punch.id for punch in response.punches] == [entry.id]
