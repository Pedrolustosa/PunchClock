from datetime import date, timedelta
from uuid import uuid4

import pytest

from punch_clock.modules.absences.domain.exceptions import InvalidAbsenceError
from tests.modules.absences.helpers import make_absence

USER = uuid4()
START = date(2026, 12, 7)


def test_covers_is_inclusive_on_both_borders() -> None:
    absence = make_absence(USER, START, date(2026, 12, 11))

    assert absence.covers(START)
    assert absence.covers(date(2026, 12, 11))
    assert absence.covers(date(2026, 12, 9))
    assert not absence.covers(date(2026, 12, 6))
    assert not absence.covers(date(2026, 12, 12))


def test_total_days_of_single_day() -> None:
    assert make_absence(USER, START).total_days == 1


def test_total_days_of_sixty_days() -> None:
    assert make_absence(USER, START, START + timedelta(days=59)).total_days == 60


def test_sixty_one_days_is_rejected() -> None:
    with pytest.raises(InvalidAbsenceError):
        make_absence(USER, START, START + timedelta(days=60))


def test_end_before_start_is_rejected() -> None:
    with pytest.raises(InvalidAbsenceError):
        make_absence(USER, START, START - timedelta(days=1))


def test_note_longer_than_limit_is_rejected() -> None:
    with pytest.raises(InvalidAbsenceError):
        make_absence(USER, START, note="x" * 201)
