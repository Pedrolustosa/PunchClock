from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import pytest

from punch_clock.modules.punches.domain.day_status import DayStatus
from punch_clock.modules.punches.domain.day_summary import summarize_day
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_type import PunchType

ENTRY_AT = datetime(2026, 12, 22, 11, 0, tzinfo=UTC)
LUNCH_START_AT = ENTRY_AT + timedelta(hours=4)
LUNCH_END_AT = LUNCH_START_AT + timedelta(hours=1)
EXIT_AT = LUNCH_END_AT + timedelta(hours=4)
USER_ID = uuid4()


def make_punches(*entries: tuple[PunchType, datetime]) -> list[Punch]:
    return [
        Punch(
            id=uuid4(),
            user_id=USER_ID,
            type=punch_type,
            punched_at=punched_at,
            work_date=date(2026, 12, 22),
        )
        for punch_type, punched_at in entries
    ]


ENTRY = (PunchType.ENTRY, ENTRY_AT)
LUNCH_START = (PunchType.LUNCH_START, LUNCH_START_AT)
LUNCH_END = (PunchType.LUNCH_END, LUNCH_END_AT)
EXIT = (PunchType.EXIT, EXIT_AT)


@pytest.mark.parametrize(
    ("entries", "now", "status", "worked", "lunch", "last_punch_at"),
    [
        pytest.param(
            (),
            ENTRY_AT,
            DayStatus.NOT_STARTED,
            timedelta(),
            timedelta(),
            None,
            id="no-punches",
        ),
        pytest.param(
            (ENTRY,),
            ENTRY_AT + timedelta(hours=2, seconds=5),
            DayStatus.WORKING,
            timedelta(hours=2, seconds=5),
            timedelta(),
            ENTRY_AT,
            id="entry-only",
        ),
        pytest.param(
            (ENTRY, LUNCH_START),
            LUNCH_START_AT + timedelta(minutes=30),
            DayStatus.ON_LUNCH,
            timedelta(hours=4),
            timedelta(minutes=30),
            LUNCH_START_AT,
            id="on-lunch",
        ),
        pytest.param(
            (ENTRY, LUNCH_START, LUNCH_END),
            LUNCH_END_AT + timedelta(hours=1),
            DayStatus.WORKING,
            timedelta(hours=5),
            timedelta(hours=1),
            LUNCH_END_AT,
            id="back-from-lunch",
        ),
        pytest.param(
            (ENTRY, LUNCH_START, LUNCH_END, EXIT),
            EXIT_AT + timedelta(hours=3),
            DayStatus.FINISHED,
            timedelta(hours=8),
            timedelta(hours=1),
            EXIT_AT,
            id="complete-day",
        ),
        pytest.param(
            (ENTRY, (PunchType.EXIT, ENTRY_AT + timedelta(hours=6))),
            ENTRY_AT + timedelta(hours=9),
            DayStatus.FINISHED,
            timedelta(hours=6),
            timedelta(),
            ENTRY_AT + timedelta(hours=6),
            id="no-lunch",
        ),
    ],
)
def test_summarize_day(
    entries: tuple[tuple[PunchType, datetime], ...],
    now: datetime,
    status: DayStatus,
    worked: timedelta,
    lunch: timedelta,
    last_punch_at: datetime | None,
) -> None:
    punches = make_punches(*entries)

    summary = summarize_day(punches, now)

    assert summary.status == status
    assert summary.worked == worked
    assert summary.lunch == lunch
    assert summary.first_entry_at == (ENTRY_AT if punches else None)
    assert summary.last_punch_at == last_punch_at


@pytest.mark.parametrize(
    "entries",
    [
        pytest.param((), id="not-started"),
        pytest.param((ENTRY, LUNCH_START, LUNCH_END, EXIT), id="finished"),
        pytest.param((ENTRY, (PunchType.EXIT, ENTRY_AT + timedelta(hours=6))), id="no-lunch"),
    ],
)
def test_summary_does_not_change_when_time_advances(
    entries: tuple[tuple[PunchType, datetime], ...],
) -> None:
    punches = make_punches(*entries)

    earlier = summarize_day(punches, EXIT_AT + timedelta(minutes=1))
    later = summarize_day(punches, EXIT_AT + timedelta(days=1))

    assert earlier == later


@pytest.mark.parametrize(
    "entries",
    [
        pytest.param((ENTRY,), id="working"),
        pytest.param((ENTRY, LUNCH_START), id="on-lunch"),
        pytest.param((ENTRY, LUNCH_START, LUNCH_END), id="back-from-lunch"),
    ],
)
def test_now_before_last_punch_never_produces_negative_values(
    entries: tuple[tuple[PunchType, datetime], ...],
) -> None:
    punches = make_punches(*entries)

    summary = summarize_day(punches, ENTRY_AT - timedelta(hours=1))

    assert summary.worked >= timedelta()
    assert summary.lunch >= timedelta()
