from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

from punch_clock.modules.absences.domain.absence_kind import AbsenceKind
from punch_clock.modules.inconsistencies.application.day_builder import build_days
from punch_clock.modules.inconsistencies.domain.detector import detect_findings
from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode
from punch_clock.modules.inconsistencies.infrastructure.sql_finding_input_reader import (
    SqlFindingInputReader,
)
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.schedules.application.schedule_book import ScheduleBook
from tests.fakes import (
    InMemoryAbsenceRepository,
    InMemoryHolidayRepository,
    InMemoryPunchRepository,
    InMemoryScheduleRepository,
)
from tests.modules.absences.helpers import make_absence
from tests.modules.closures.helpers import make_schedule
from tests.modules.holidays.helpers import make_holiday
from tests.modules.timesheets.helpers import RECIFE

ANA = uuid4()
MONDAY = date(2026, 12, 14)


def punch(day: date, kind: PunchType, utc: datetime) -> Punch:
    return Punch(id=uuid4(), user_id=ANA, type=kind, punched_at=utc, work_date=day)


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=UTC) + timedelta(hours=3)


def full(day: date) -> list[Punch]:
    return [
        punch(day, PunchType.ENTRY, at(day, 8)),
        punch(day, PunchType.LUNCH_START, at(day, 12)),
        punch(day, PunchType.LUNCH_END, at(day, 13)),
        punch(day, PunchType.EXIT, at(day, 17)),
    ]


class TestBuildDays:
    def test_converts_to_local_time_and_orders(self) -> None:
        day = MONDAY
        late = punch(day, PunchType.EXIT, datetime(2026, 12, 15, 1, 30, tzinfo=UTC))
        entry = punch(day, PunchType.ENTRY, at(day, 14))

        [built] = build_days([late, entry], ScheduleBook.of([]), [], set(), RECIFE)

        assert [item.type for item in built.punches] == ["Entry", "Exit"]
        assert built.punches[1].at.hour == 22
        assert built.punches[1].at.minute == 30
        codes = [finding.code for finding in detect_findings([built], [])]
        assert InconsistencyCode.UNUSUAL_HOUR in codes

    def test_uses_schedule_lunch_or_default(self) -> None:
        schedule = make_schedule(ANA, lunch=30)

        [with_schedule] = build_days(full(MONDAY), ScheduleBook.of([schedule]), [], set(), RECIFE)
        [default] = build_days(full(MONDAY), ScheduleBook.of([]), [], set(), RECIFE)

        assert with_schedule.expected_lunch_minutes == 30
        assert default.expected_lunch_minutes == 60

    def test_holiday_and_weekend_are_not_work_days(self) -> None:
        saturday = date(2026, 12, 19)

        days = build_days(full(MONDAY) + full(saturday), ScheduleBook.of([]), [], {MONDAY}, RECIFE)

        assert [(day.is_work_day, day.expected_lunch_minutes) for day in days] == [
            (False, None),
            (False, None),
        ]

    def test_absence_kind_is_attached(self) -> None:
        vacation = make_absence(ANA, MONDAY - timedelta(days=2), MONDAY)
        compensation = make_absence(ANA, MONDAY + timedelta(days=1), kind=AbsenceKind.COMPENSATION)
        tuesday = MONDAY + timedelta(days=1)

        days = build_days(
            full(MONDAY) + full(tuesday),
            ScheduleBook.of([]),
            [vacation, compensation],
            set(),
            RECIFE,
        )

        assert [day.absence_kind for day in days] == ["Vacation", "Compensation"]
        assert all(day.expected_lunch_minutes is None for day in days)
        findings = detect_findings(days, [])
        assert [(finding.work_date, finding.code) for finding in findings] == [
            (MONDAY, InconsistencyCode.PUNCH_DURING_ABSENCE)
        ]

    def test_holiday_with_vacation_is_not_flagged(self) -> None:
        vacation = make_absence(ANA, MONDAY)

        days = build_days(full(MONDAY), ScheduleBook.of([]), [vacation], {MONDAY}, RECIFE)

        assert detect_findings(days, []) == []


class TestReader:
    async def test_reads_once_per_source_and_splits_history(self) -> None:
        old = MONDAY - timedelta(days=60)
        too_old = MONDAY - timedelta(days=61)
        punches = InMemoryPunchRepository(
            full(too_old) + full(old) + full(MONDAY) + full(MONDAY + timedelta(days=1))
        )
        holidays = InMemoryHolidayRepository([make_holiday(MONDAY + timedelta(days=1))])
        reader = SqlFindingInputReader(
            punches,
            InMemoryScheduleRepository([make_schedule(ANA)]),
            InMemoryAbsenceRepository(),
            holidays,
            RECIFE,
        )

        result = await reader.read([ANA], MONDAY, MONDAY + timedelta(days=1))

        assert [day.work_date for day in result.days] == [MONDAY, MONDAY + timedelta(days=1)]
        assert [day.work_date for day in result.history] == [old]
        assert result.days[1].is_work_day is False
        assert holidays.range_queries == [(old, MONDAY + timedelta(days=1))]

    async def test_no_users_reads_nothing(self) -> None:
        holidays = InMemoryHolidayRepository()
        reader = SqlFindingInputReader(
            InMemoryPunchRepository(),
            InMemoryScheduleRepository(),
            InMemoryAbsenceRepository(),
            holidays,
            RECIFE,
        )

        result = await reader.read([], MONDAY, MONDAY)

        assert (result.days, result.history) == ([], [])
        assert holidays.range_queries == []
