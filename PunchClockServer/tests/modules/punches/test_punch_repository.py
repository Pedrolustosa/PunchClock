from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import pytest

from punch_clock.modules.punches.domain.exceptions import PunchAlreadyRegisteredError
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.punches.infrastructure.punch_repository import SqlAlchemyPunchRepository
from tests.fakes import make_user
from tests.sql_database import sql_session

ANA = make_user(email="ana@punchclock.dev")
BRUNO = make_user(email="bruno@punchclock.dev")
DAY = date(2026, 12, 10)


def punch(
    user_id=ANA.id, day: date = DAY, kind: PunchType = PunchType.ENTRY, hour: int = 11
) -> Punch:
    return Punch(
        id=uuid4(),
        user_id=user_id,
        type=kind,
        punched_at=datetime(day.year, day.month, day.day, hour, tzinfo=UTC),
        work_date=day,
    )


def ids(punches: list[Punch]) -> list:
    return [item.id for item in punches]


async def test_add_and_get() -> None:
    async with sql_session(ANA) as session:
        repository = SqlAlchemyPunchRepository(session)
        entry = punch()
        await repository.add(entry)

        stored = await repository.get_by_id(entry.id)

        assert stored is not None
        assert (stored.user_id, stored.type, stored.work_date, stored.origin) == (
            ANA.id,
            PunchType.ENTRY,
            DAY,
            entry.origin,
        )
        assert await repository.get_by_id(uuid4()) is None


async def test_the_same_type_twice_on_a_day_is_refused() -> None:
    async with sql_session(ANA) as session:
        repository = SqlAlchemyPunchRepository(session)
        await repository.add(punch())

        with pytest.raises(PunchAlreadyRegisteredError):
            await repository.add(punch(hour=12))


async def test_list_by_ids_reads_in_batch() -> None:
    async with sql_session(ANA) as session:
        repository = SqlAlchemyPunchRepository(session)
        entry = punch()
        exit_ = punch(kind=PunchType.EXIT, hour=20)
        await repository.add(entry)
        await repository.add(exit_)

        assert set(ids(await repository.list_by_ids([entry.id, exit_.id, uuid4()]))) == {
            entry.id,
            exit_.id,
        }
        assert await repository.list_by_ids([]) == []


async def test_list_by_user_and_date_is_ordered_by_time() -> None:
    async with sql_session(ANA, BRUNO) as session:
        repository = SqlAlchemyPunchRepository(session)
        exit_ = punch(kind=PunchType.EXIT, hour=20)
        entry = punch(hour=11)
        for item in (exit_, entry, punch(day=DAY + timedelta(days=1)), punch(user_id=BRUNO.id)):
            await repository.add(item)

        assert ids(await repository.list_by_user_and_date(ANA.id, DAY)) == [entry.id, exit_.id]


async def test_period_queries_include_both_edges() -> None:
    async with sql_session(ANA, BRUNO) as session:
        repository = SqlAlchemyPunchRepository(session)
        start = date(2026, 12, 1)
        end = date(2026, 12, 31)
        first = punch(day=start)
        last = punch(day=end)
        bruno = punch(user_id=BRUNO.id, day=end, hour=12)
        for item in (
            last,
            first,
            bruno,
            punch(day=date(2026, 11, 30)),
            punch(day=date(2027, 1, 1)),
        ):
            await repository.add(item)

        own = await repository.list_by_user_and_period(ANA.id, start, end)
        both = await repository.list_by_users_and_period([ANA.id, BRUNO.id], start, end)

        assert ids(own) == [first.id, last.id]
        assert ids(both) == [first.id, last.id, bruno.id]
        assert ids(await repository.list_by_users_and_period([BRUNO.id], start, start)) == []
        assert await repository.list_by_users_and_period([], start, end) == []


async def test_list_by_date_for_users_reads_in_batch() -> None:
    async with sql_session(ANA, BRUNO) as session:
        repository = SqlAlchemyPunchRepository(session)
        ana = punch(hour=11)
        bruno = punch(user_id=BRUNO.id, hour=10)
        for item in (ana, bruno, punch(day=DAY + timedelta(days=1))):
            await repository.add(item)

        assert ids(await repository.list_by_date_for_users(DAY, [ANA.id, BRUNO.id])) == [
            bruno.id,
            ana.id,
        ]
        assert ids(await repository.list_by_date_for_users(DAY, [ANA.id])) == [ana.id]
        assert await repository.list_by_date_for_users(DAY, []) == []


async def test_first_work_dates_per_user() -> None:
    async with sql_session(ANA, BRUNO) as session:
        repository = SqlAlchemyPunchRepository(session)
        for item in (
            punch(day=date(2026, 12, 5)),
            punch(day=date(2026, 11, 3)),
            punch(user_id=BRUNO.id, day=date(2026, 12, 7)),
        ):
            await repository.add(item)

        assert await repository.get_first_work_date(ANA.id) == date(2026, 11, 3)
        assert await repository.get_first_work_date(uuid4()) is None
        assert await repository.get_first_work_dates() == {
            ANA.id: date(2026, 11, 3),
            BRUNO.id: date(2026, 12, 7),
        }
