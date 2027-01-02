from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from uuid import uuid4

from punch_clock.modules.adjustments.domain.adjustment_kind import AdjustmentKind
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.adjustments.infrastructure.adjustment_repository import (
    SqlAlchemyAdjustmentRepository,
)
from punch_clock.modules.punches.domain.punch_type import PunchType
from tests.fakes import make_user
from tests.modules.adjustments.helpers import DAY, NOW, at, make_request
from tests.sql_database import sql_session, sql_sessions

ANA = make_user(email="ana@punchclock.dev", full_name="Ana Souza")
BRUNO = make_user(email="bruno@punchclock.dev", full_name="Bruno 100%_Lima")


def add_request(
    user_id=ANA.id,
    status: AdjustmentStatus = AdjustmentStatus.PENDING,
    work_date: date = DAY,
    minutes: int = 0,
    punch_type: PunchType = PunchType.ENTRY,
):
    return make_request(
        AdjustmentKind.ADD,
        punch_type=punch_type,
        requested_at=at(8, day=work_date),
        user_id=user_id,
        work_date=work_date,
        status=status,
        created_at=NOW + timedelta(minutes=minutes),
    )


def change_request(punch_id, status: AdjustmentStatus = AdjustmentStatus.PENDING):
    return make_request(
        AdjustmentKind.CHANGE,
        punch_id=punch_id,
        requested_at=at(9),
        user_id=ANA.id,
        status=status,
    )


async def test_add_get_and_get_for_user() -> None:
    async with sql_session(ANA, BRUNO) as session:
        repository = SqlAlchemyAdjustmentRepository(session)
        request = add_request()
        await repository.add(request)

        assert await repository.get_by_id(request.id) == request
        assert await repository.get_by_id(uuid4()) is None
        assert await repository.get_by_id_for_user(request.id, ANA.id) == request
        assert await repository.get_by_id_for_user(request.id, BRUNO.id) is None


async def test_update_changes_status_and_ignores_a_missing_request() -> None:
    async with sql_session(ANA) as session:
        repository = SqlAlchemyAdjustmentRepository(session)
        request = add_request()
        await repository.add(request)
        cancelled = replace(
            request, status=AdjustmentStatus.CANCELLED, updated_at=NOW + timedelta(hours=1)
        )

        await repository.update(cancelled)
        await repository.update(replace(cancelled, id=uuid4()))

        stored = await repository.get_by_id(request.id)
        assert stored is not None
        assert stored.status == AdjustmentStatus.CANCELLED
        assert stored.updated_at == NOW + timedelta(hours=1)


async def test_exists_pending_for_an_added_punch_matches_day_and_type() -> None:
    async with sql_session(ANA, BRUNO) as session:
        repository = SqlAlchemyAdjustmentRepository(session)
        await repository.add(add_request())
        await repository.add(
            add_request(status=AdjustmentStatus.REJECTED, punch_type=PunchType.EXIT)
        )

        exists = repository.exists_pending
        assert await exists(ANA.id, AdjustmentKind.ADD, DAY, PunchType.ENTRY, None)
        assert not await exists(ANA.id, AdjustmentKind.ADD, DAY, PunchType.LUNCH_START, None)
        assert not await exists(
            ANA.id, AdjustmentKind.ADD, DAY + timedelta(days=1), PunchType.ENTRY, None
        )
        assert not await exists(ANA.id, AdjustmentKind.ADD, DAY, PunchType.EXIT, None)
        assert not await exists(BRUNO.id, AdjustmentKind.ADD, DAY, PunchType.ENTRY, None)


async def test_exists_pending_for_a_changed_punch_matches_the_punch() -> None:
    async with sql_session(ANA) as session:
        repository = SqlAlchemyAdjustmentRepository(session)
        punch_id = uuid4()
        decided = uuid4()
        await repository.add(change_request(punch_id))
        await repository.add(change_request(decided, status=AdjustmentStatus.APPROVED))

        assert await repository.exists_pending(ANA.id, AdjustmentKind.CHANGE, DAY, None, punch_id)
        assert await repository.exists_pending(ANA.id, AdjustmentKind.REMOVE, DAY, None, punch_id)
        assert not await repository.exists_pending(
            ANA.id, AdjustmentKind.CHANGE, DAY, None, decided
        )
        assert not await repository.exists_pending(
            ANA.id, AdjustmentKind.CHANGE, DAY, None, uuid4()
        )


async def test_search_by_user_filters_status_and_paginates_newest_first() -> None:
    async with sql_session(ANA, BRUNO) as session:
        repository = SqlAlchemyAdjustmentRepository(session)
        first = add_request(minutes=1)
        second = add_request(minutes=2, status=AdjustmentStatus.APPROVED)
        third = add_request(minutes=3)
        for request in (first, second, third, add_request(user_id=BRUNO.id, minutes=4)):
            await repository.add(request)

        page_one, total = await repository.search_by_user(ANA.id, None, 1, 2)
        page_two, _ = await repository.search_by_user(ANA.id, None, 2, 2)
        pending, pending_total = await repository.search_by_user(
            ANA.id, AdjustmentStatus.PENDING, 1, 10
        )

        assert total == 3
        assert [request.id for request in page_one] == [third.id, second.id]
        assert [request.id for request in page_two] == [first.id]
        assert pending_total == 2
        assert [request.id for request in pending] == [third.id, first.id]


async def test_search_all_lists_pending_oldest_first_then_the_rest_newest_first() -> None:
    async with sql_session(ANA, BRUNO) as session:
        repository = SqlAlchemyAdjustmentRepository(session)
        old_pending = add_request(minutes=1)
        new_pending = add_request(user_id=BRUNO.id, minutes=5)
        old_decided = add_request(minutes=2, status=AdjustmentStatus.APPROVED)
        new_decided = add_request(minutes=6, status=AdjustmentStatus.REJECTED)
        for request in (new_decided, old_decided, new_pending, old_pending):
            await repository.add(request)

        listed, total = await repository.search_all(None, None, 1, 10)
        rejected, rejected_total = await repository.search_all(
            AdjustmentStatus.REJECTED, None, 1, 10
        )
        paged, _ = await repository.search_all(None, None, 2, 3)

        assert total == 4
        assert [request.id for request in listed] == [
            old_pending.id,
            new_pending.id,
            new_decided.id,
            old_decided.id,
        ]
        assert rejected_total == 1
        assert [request.id for request in rejected] == [new_decided.id]
        assert [request.id for request in paged] == [old_decided.id]


async def test_search_all_limits_to_users_and_matches_name_or_email() -> None:
    async with sql_session(ANA, BRUNO) as session:
        repository = SqlAlchemyAdjustmentRepository(session)
        ana = add_request(minutes=1)
        bruno = add_request(user_id=BRUNO.id, minutes=2)
        await repository.add(ana)
        await repository.add(bruno)

        team, team_total = await repository.search_all(None, None, 1, 10, user_ids=[BRUNO.id])
        nobody, nobody_total = await repository.search_all(None, None, 1, 10, user_ids=[])
        by_name, _ = await repository.search_all(None, "SOUZA", 1, 10)
        by_email, _ = await repository.search_all(None, "bruno@punch", 1, 10)
        literal, _ = await repository.search_all(None, "100%_", 1, 10)

        assert team_total == 1
        assert [request.id for request in team] == [bruno.id]
        assert (nobody, nobody_total) == ([], 0)
        assert [request.id for request in by_name] == [ana.id]
        assert [request.id for request in by_email] == [bruno.id]
        assert [request.id for request in literal] == [bruno.id]


async def test_claim_pending_is_won_only_once() -> None:
    async with sql_session(ANA) as session:
        repository = SqlAlchemyAdjustmentRepository(session)
        request = add_request()
        await repository.add(request)
        decided_at = NOW + timedelta(hours=2)
        reviewer = uuid4()

        first = await repository.claim_pending(
            request.id, reviewer, decided_at, AdjustmentStatus.APPROVED, "Ok"
        )
        second = await repository.claim_pending(
            request.id, uuid4(), decided_at, AdjustmentStatus.REJECTED, "Não"
        )
        missing = await repository.claim_pending(
            uuid4(), reviewer, decided_at, AdjustmentStatus.APPROVED, None
        )
        session.expire_all()
        stored = await repository.get_by_id(request.id)

        assert (first, second, missing) == (True, False, False)
        assert stored is not None
        assert stored.status == AdjustmentStatus.APPROVED
        assert stored.decided_by == reviewer
        assert stored.decided_at == decided_at
        assert stored.decision_note == "Ok"
        assert stored.updated_at == decided_at


async def test_claim_pending_across_two_sessions_has_one_winner(tmp_path: Path) -> None:
    async with sql_sessions(ANA, path=tmp_path / "claims.db") as factory:
        request = add_request()
        async with factory() as session:
            await SqlAlchemyAdjustmentRepository(session).add(request)
            await session.commit()

        async with factory() as first_session, factory() as second_session:
            first = await SqlAlchemyAdjustmentRepository(first_session).claim_pending(
                request.id, uuid4(), NOW, AdjustmentStatus.APPROVED, None
            )
            await first_session.commit()
            second = await SqlAlchemyAdjustmentRepository(second_session).claim_pending(
                request.id, uuid4(), NOW, AdjustmentStatus.REJECTED, None
            )
            await second_session.commit()

        async with factory() as session:
            stored = await SqlAlchemyAdjustmentRepository(session).get_by_id(request.id)

    assert (first, second) == (True, False)
    assert stored is not None
    assert stored.status == AdjustmentStatus.APPROVED


async def test_count_pending_by_team_and_by_inclusive_period() -> None:
    async with sql_session(ANA, BRUNO) as session:
        repository = SqlAlchemyAdjustmentRepository(session)
        start = date(2026, 12, 1)
        end = date(2026, 12, 31)
        for request in (
            add_request(work_date=start),
            add_request(work_date=end, punch_type=PunchType.EXIT),
            add_request(work_date=date(2026, 11, 30)),
            add_request(work_date=date(2027, 1, 1)),
            add_request(work_date=DAY, status=AdjustmentStatus.APPROVED),
            add_request(user_id=BRUNO.id, work_date=DAY),
        ):
            await repository.add(request)

        assert await repository.count_pending() == 5
        assert await repository.count_pending([BRUNO.id]) == 1
        assert await repository.count_pending([]) == 0
        assert await repository.count_pending_in_period(start, end) == 3
        assert await repository.count_pending_in_period(end, end) == 1
        assert await repository.count_pending_in_period(date(2026, 10, 1), date(2026, 10, 31)) == 0
