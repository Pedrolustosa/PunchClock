from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from uuid import UUID

from punch_clock.modules.reports.domain.employee_day import EmployeeDay


class OccurrenceType(StrEnum):
    UNJUSTIFIED_ABSENCE = "UnjustifiedAbsence"
    LATE = "Late"
    EARLY_LEAVE = "EarlyLeave"
    INCOMPLETE_DAY = "IncompleteDay"


TYPE_ORDER = {kind: index for index, kind in enumerate(OccurrenceType)}


@dataclass(frozen=True, slots=True)
class Occurrence:
    day: date
    weekday: str
    user_id: UUID
    full_name: str
    type: OccurrenceType
    value_seconds: int | None


def day_occurrences(day: EmployeeDay) -> list[Occurrence]:
    found: list[tuple[OccurrenceType, int | None]] = []
    if day.is_unjustified_absence:
        found.append((OccurrenceType.UNJUSTIFIED_ABSENCE, day.expected_seconds))
    if day.late_seconds > 0:
        found.append((OccurrenceType.LATE, day.late_seconds))
    if day.early_leave_seconds > 0:
        found.append((OccurrenceType.EARLY_LEAVE, day.early_leave_seconds))
    if day.is_incomplete:
        found.append((OccurrenceType.INCOMPLETE_DAY, None))
    return [
        Occurrence(day.day, day.weekday, day.user_id, day.full_name, kind, value)
        for kind, value in found
    ]


def extract_occurrences(
    days: Iterable[EmployeeDay], date_from: date, date_to: date
) -> list[Occurrence]:
    occurrences = [
        occurrence
        for day in days
        if date_from <= day.day <= date_to
        for occurrence in day_occurrences(day)
    ]
    return sorted(
        occurrences,
        key=lambda item: (
            -item.day.toordinal(),
            item.full_name.casefold(),
            str(item.user_id),
            TYPE_ORDER[item.type],
        ),
    )
