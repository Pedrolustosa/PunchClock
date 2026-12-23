from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from punch_clock.modules.punches.domain.day_status import DayStatus
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_type import PunchType

STATUS_BY_LAST_PUNCH: dict[PunchType | None, DayStatus] = {
    None: DayStatus.NOT_STARTED,
    PunchType.ENTRY: DayStatus.WORKING,
    PunchType.LUNCH_START: DayStatus.ON_LUNCH,
    PunchType.LUNCH_END: DayStatus.WORKING,
    PunchType.EXIT: DayStatus.FINISHED,
}

ZERO = timedelta()


@dataclass(frozen=True, slots=True)
class DaySummary:
    status: DayStatus
    worked: timedelta
    lunch: timedelta
    first_entry_at: datetime | None
    last_punch_at: datetime | None


def _interval(start: datetime | None, end: datetime | None, now: datetime) -> timedelta:
    if start is None:
        return ZERO
    return max((end or now) - start, ZERO)


def summarize_day(punches: Sequence[Punch], now: datetime) -> DaySummary:
    times = {punch.type: punch.punched_at for punch in punches}
    last = punches[-1] if punches else None

    morning_end = times.get(PunchType.LUNCH_START, times.get(PunchType.EXIT))
    worked = _interval(times.get(PunchType.ENTRY), morning_end, now) + _interval(
        times.get(PunchType.LUNCH_END), times.get(PunchType.EXIT), now
    )
    lunch = _interval(times.get(PunchType.LUNCH_START), times.get(PunchType.LUNCH_END), now)

    return DaySummary(
        status=STATUS_BY_LAST_PUNCH[last.type if last else None],
        worked=worked,
        lunch=lunch,
        first_entry_at=times.get(PunchType.ENTRY),
        last_punch_at=last.punched_at if last else None,
    )
