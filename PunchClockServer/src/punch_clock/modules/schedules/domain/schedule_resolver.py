from collections.abc import Iterable
from datetime import date

from punch_clock.modules.schedules.domain.work_schedule import WorkSchedule


def resolve_schedule_for_date(versions: Iterable[WorkSchedule], day: date) -> WorkSchedule | None:
    ordered = sorted(versions, key=lambda version: version.effective_from)
    if not ordered:
        return None
    started = [version for version in ordered if version.effective_from <= day]
    return started[-1] if started else ordered[0]
