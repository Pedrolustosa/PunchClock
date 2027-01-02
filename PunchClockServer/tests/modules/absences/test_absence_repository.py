from datetime import date, timedelta
from uuid import uuid4

from punch_clock.modules.absences.domain.absence_kind import AbsenceKind
from punch_clock.modules.absences.infrastructure.absence_repository import (
    SqlAlchemyAbsenceRepository,
    escape_like,
)
from tests.fakes import make_user
from tests.modules.absences.helpers import NOW, make_absence
from tests.sql_database import sql_session

ANA = make_user(email="ana@punchclock.dev", full_name="Ana Souza")
BRUNO = make_user(email="bruno@punchclock.dev", full_name="Bruno 100%_Lima")
START = date(2026, 12, 10)
END = date(2026, 12, 12)


async def test_add_get_and_delete() -> None:
    async with sql_session(ANA) as session:
        repository = SqlAlchemyAbsenceRepository(session)
        absence = make_absence(ANA.id, START, END, note="Viagem")
        await repository.add(absence)

        assert await repository.get_by_id(absence.id) == absence
        assert await repository.get_by_id(uuid4()) is None

        await repository.delete(absence)
        assert await repository.get_by_id(absence.id) is None


async def test_overlap_includes_both_edges() -> None:
    async with sql_session(ANA, BRUNO) as session:
        repository = SqlAlchemyAbsenceRepository(session)
        await repository.add(make_absence(ANA.id, START, END))

        assert await repository.exists_overlap(ANA.id, END, END + timedelta(days=3))
        assert await repository.exists_overlap(ANA.id, START - timedelta(days=3), START)
        assert not await repository.exists_overlap(
            ANA.id, END + timedelta(days=1), date(2026, 12, 20)
        )
        assert not await repository.exists_overlap(
            ANA.id, date(2026, 12, 1), START - timedelta(days=1)
        )
        assert not await repository.exists_overlap(BRUNO.id, START, END)


async def test_list_overlapping_is_ordered_and_limited_to_the_user() -> None:
    async with sql_session(ANA, BRUNO) as session:
        repository = SqlAlchemyAbsenceRepository(session)
        later = make_absence(ANA.id, date(2026, 12, 20), date(2026, 12, 21))
        earlier = make_absence(ANA.id, START, END)
        outside = make_absence(ANA.id, date(2026, 12, 25))
        await repository.add(later)
        await repository.add(earlier)
        await repository.add(outside)
        await repository.add(make_absence(BRUNO.id, START, END))

        found = await repository.list_overlapping(ANA.id, END, date(2026, 12, 20))

        assert [absence.id for absence in found] == [earlier.id, later.id]


async def test_list_overlapping_for_users_reads_in_batch() -> None:
    async with sql_session(ANA, BRUNO) as session:
        repository = SqlAlchemyAbsenceRepository(session)
        ana = make_absence(ANA.id, START, END)
        bruno = make_absence(BRUNO.id, END, END)
        await repository.add(ana)
        await repository.add(bruno)
        await repository.add(make_absence(uuid4(), START, END))

        found = await repository.list_overlapping_for_users([ANA.id, BRUNO.id], END, END)
        before = await repository.list_overlapping_for_users(
            [ANA.id], date(2026, 12, 1), date(2026, 12, 9)
        )

        assert {absence.id for absence in found} == {ana.id, bruno.id}
        assert [absence.id for absence in found][0] == ana.id
        assert before == []
        assert await repository.list_overlapping_for_users([], START, END) == []


async def test_list_covering_date_matches_first_and_last_day() -> None:
    async with sql_session(ANA, BRUNO) as session:
        repository = SqlAlchemyAbsenceRepository(session)
        absence = make_absence(ANA.id, START, END)
        await repository.add(absence)
        await repository.add(make_absence(BRUNO.id, START, END))

        assert await repository.list_covering_date(START, [ANA.id]) == [absence]
        assert await repository.list_covering_date(END, [ANA.id]) == [absence]
        assert await repository.list_covering_date(END + timedelta(days=1), [ANA.id]) == []
        assert await repository.list_covering_date(START - timedelta(days=1), [ANA.id]) == []
        assert await repository.list_covering_date(START, []) == []


async def test_search_filters_by_user_kind_and_inclusive_period() -> None:
    async with sql_session(ANA, BRUNO) as session:
        repository = SqlAlchemyAbsenceRepository(session)
        vacation = make_absence(ANA.id, START, END)
        certificate = make_absence(ANA.id, date(2026, 12, 20), kind=AbsenceKind.MEDICAL_CERTIFICATE)
        other = make_absence(BRUNO.id, START, END)
        for absence in (vacation, certificate, other):
            await repository.add(absence)

        by_user, by_user_total = await repository.search(ANA.id, None, None, None, None, 1, 10)
        by_kind, _ = await repository.search(
            None, AbsenceKind.MEDICAL_CERTIFICATE, None, None, None, 1, 10
        )
        from_end, _ = await repository.search(ANA.id, None, END, None, None, 1, 10)
        to_start, _ = await repository.search(ANA.id, None, None, START, None, 1, 10)
        between, _ = await repository.search(
            ANA.id, None, END + timedelta(days=1), date(2026, 12, 19), None, 1, 10
        )

        assert by_user_total == 2
        assert [absence.id for absence in by_user] == [certificate.id, vacation.id]
        assert [absence.id for absence in by_kind] == [certificate.id]
        assert [absence.id for absence in from_end] == [certificate.id, vacation.id]
        assert [absence.id for absence in to_start] == [vacation.id]
        assert between == []


async def test_search_matches_name_or_email_and_escapes_wildcards() -> None:
    async with sql_session(ANA, BRUNO) as session:
        repository = SqlAlchemyAbsenceRepository(session)
        ana = make_absence(ANA.id, START, END)
        bruno = make_absence(BRUNO.id, START, END)
        await repository.add(ana)
        await repository.add(bruno)

        by_name, _ = await repository.search(None, None, None, None, "souza", 1, 10)
        by_email, _ = await repository.search(None, None, None, None, "BRUNO@", 1, 10)
        literal, _ = await repository.search(None, None, None, None, "100%_", 1, 10)
        wildcard, total = await repository.search(None, None, None, None, "%", 1, 10)

        assert [absence.id for absence in by_name] == [ana.id]
        assert [absence.id for absence in by_email] == [bruno.id]
        assert [absence.id for absence in literal] == [bruno.id]
        assert [absence.id for absence in wildcard] == [bruno.id]
        assert total == 1


async def test_search_paginates_newest_first_with_a_stable_tie_break() -> None:
    async with sql_session(ANA) as session:
        repository = SqlAlchemyAbsenceRepository(session)
        oldest = make_absence(ANA.id, date(2026, 12, 1))
        same_day_older = make_absence(ANA.id, date(2026, 12, 15), created_at=NOW)
        same_day_newer = make_absence(
            ANA.id, date(2026, 12, 15), created_at=NOW + timedelta(hours=1)
        )
        newest = make_absence(ANA.id, date(2026, 12, 20))
        for absence in (oldest, same_day_older, same_day_newer, newest):
            await repository.add(absence)

        first, total = await repository.search(ANA.id, None, None, None, None, 1, 2)
        second, _ = await repository.search(ANA.id, None, None, None, None, 2, 2)
        beyond, beyond_total = await repository.search(ANA.id, None, None, None, None, 3, 2)

        assert total == 4
        assert [absence.id for absence in first] == [newest.id, same_day_newer.id]
        assert [absence.id for absence in second] == [same_day_older.id, oldest.id]
        assert beyond == []
        assert beyond_total == 4


def test_escape_like_escapes_the_escape_character_first() -> None:
    assert escape_like("a\\b%c_d") == "a\\\\b\\%c\\_d"
