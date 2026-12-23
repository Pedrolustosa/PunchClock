import pytest

from punch_clock.modules.punches.domain.punch_sequence import allowed_punch_types
from punch_clock.modules.punches.domain.punch_type import PunchType


@pytest.mark.parametrize(
    ("last", "expected"),
    [
        (None, (PunchType.ENTRY,)),
        (PunchType.ENTRY, (PunchType.LUNCH_START, PunchType.EXIT)),
        (PunchType.LUNCH_START, (PunchType.LUNCH_END,)),
        (PunchType.LUNCH_END, (PunchType.EXIT,)),
        (PunchType.EXIT, ()),
    ],
)
def test_allowed_punch_types(last: PunchType | None, expected: tuple[PunchType, ...]) -> None:
    assert allowed_punch_types(last) == expected
