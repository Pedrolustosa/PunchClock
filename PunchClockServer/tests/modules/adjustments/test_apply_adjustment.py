import pytest

from punch_clock.modules.adjustments.domain.apply_adjustment import apply_adjustment
from punch_clock.modules.adjustments.domain.check_adjustment import check_adjustment
from punch_clock.modules.adjustments.domain.exceptions import InvalidAdjustmentError
from punch_clock.modules.punches.domain.punch_type import PunchType
from tests.modules.adjustments.helpers import add, at, change, full_day, remove, snapshot

ENTRY, LUNCH_START, LUNCH_END, EXIT = (
    PunchType.ENTRY,
    PunchType.LUNCH_START,
    PunchType.LUNCH_END,
    PunchType.EXIT,
)


def types_of(punches) -> list[PunchType]:
    return [punch.type for punch in punches]


def test_change_entry_earlier_is_valid() -> None:
    day = full_day()

    after = check_adjustment(day, change(day[0], 7, 30))

    assert after[0].punched_at == at(7, 30)
    assert after[0].punch_id == day[0].punch_id
    assert types_of(after) == [ENTRY, LUNCH_START, LUNCH_END, EXIT]


def test_change_entry_after_lunch_start_is_invalid() -> None:
    day = full_day()

    with pytest.raises(InvalidAdjustmentError, match="'LunchStart' must be later than 'Entry'"):
        check_adjustment(day, change(day[0], 12, 30))


def test_change_entry_equal_to_lunch_start_is_invalid() -> None:
    day = full_day()

    with pytest.raises(InvalidAdjustmentError):
        check_adjustment(day, change(day[0], 12, 0))


def test_remove_exit_is_valid() -> None:
    day = full_day()

    assert types_of(check_adjustment(day, remove(day[3]))) == [ENTRY, LUNCH_START, LUNCH_END]


def test_remove_entry_is_invalid() -> None:
    day = full_day()

    with pytest.raises(InvalidAdjustmentError, match="requires a previous 'Entry'"):
        check_adjustment(day, remove(day[0]))


def test_remove_lunch_start_with_lunch_end_is_invalid() -> None:
    day = full_day()

    with pytest.raises(InvalidAdjustmentError, match="'LunchEnd' requires a previous 'LunchStart'"):
        check_adjustment(day, remove(day[1]))


def test_only_entry_accepts_exit_later() -> None:
    day = [snapshot(ENTRY, 8)]

    assert types_of(check_adjustment(day, add(EXIT, 17))) == [ENTRY, EXIT]


def test_only_entry_rejects_exit_before_entry() -> None:
    with pytest.raises(InvalidAdjustmentError, match="'Exit' must be later than 'Entry'"):
        check_adjustment([snapshot(ENTRY, 8)], add(EXIT, 7))


def test_only_entry_rejects_lunch_end_without_lunch_start() -> None:
    with pytest.raises(InvalidAdjustmentError, match="'LunchEnd' requires a previous 'LunchStart'"):
        check_adjustment([snapshot(ENTRY, 8)], add(LUNCH_END, 13))


def test_only_entry_rejects_second_entry() -> None:
    with pytest.raises(InvalidAdjustmentError, match="only be registered once"):
        check_adjustment([snapshot(ENTRY, 8)], add(ENTRY, 7))


def test_empty_day_accepts_entry() -> None:
    assert types_of(check_adjustment([], add(ENTRY, 8))) == [ENTRY]


def test_empty_day_rejects_exit() -> None:
    with pytest.raises(InvalidAdjustmentError):
        check_adjustment([], add(EXIT, 17))


def test_entry_and_exit_accept_lunch_start() -> None:
    day = [snapshot(ENTRY, 8), snapshot(EXIT, 17)]

    assert types_of(check_adjustment(day, add(LUNCH_START, 12))) == [ENTRY, LUNCH_START, EXIT]


def test_entry_and_exit_reject_lunch_end_without_lunch_start() -> None:
    day = [snapshot(ENTRY, 8), snapshot(EXIT, 17)]

    with pytest.raises(InvalidAdjustmentError):
        check_adjustment(day, add(LUNCH_END, 13))


def test_exit_cannot_come_before_other_punches() -> None:
    day = full_day()

    with pytest.raises(InvalidAdjustmentError, match="'Exit' must be later than 'LunchEnd'"):
        check_adjustment(day, change(day[3], 12, 30))


def test_apply_returns_canonical_order_without_mutating_input() -> None:
    day = [snapshot(EXIT, 17), snapshot(ENTRY, 8)]
    original = list(day)

    after = apply_adjustment(day, add(LUNCH_START, 12))

    assert types_of(after) == [ENTRY, LUNCH_START, EXIT]
    assert day == original
    assert after is not day


def test_change_of_punch_outside_day_is_invalid() -> None:
    other = snapshot(ENTRY, 8)

    with pytest.raises(InvalidAdjustmentError, match="not part of this day"):
        apply_adjustment(full_day(), change(other, 7))
