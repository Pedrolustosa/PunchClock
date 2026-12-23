from collections.abc import Sequence
from datetime import datetime

from punch_clock.modules.punches.domain.punch_sequence import NEXT_PUNCH_TYPES
from punch_clock.modules.punches.domain.punch_type import PunchType

PUNCH_ORDER: tuple[PunchType, ...] = tuple(PunchType)


def previous_punch_types(punch_type: PunchType) -> tuple[PunchType | None, ...]:
    return tuple(
        previous for previous, allowed in NEXT_PUNCH_TYPES.items() if punch_type in allowed
    )


def validate_day_punches(punches: Sequence[tuple[PunchType, datetime]]) -> str | None:
    types = [punch_type for punch_type, _ in punches]
    for punch_type in PUNCH_ORDER:
        if types.count(punch_type) > 1:
            return f"The punch '{punch_type}' can only be registered once per day."

    present: set[PunchType | None] = {None, *types}
    for punch_type in PUNCH_ORDER:
        previous = previous_punch_types(punch_type)
        if punch_type in present and present.isdisjoint(previous):
            expected = " or ".join(f"'{candidate}'" for candidate in previous)
            return f"The punch '{punch_type}' requires a previous {expected}."

    ordered = sorted(punches, key=lambda punch: PUNCH_ORDER.index(punch[0]))
    for (earlier, earlier_at), (later, later_at) in zip(ordered, ordered[1:], strict=False):
        if later_at <= earlier_at:
            return f"The punch '{later}' must be later than '{earlier}'."
    return None
