from dataclasses import dataclass
from datetime import date
from uuid import UUID

from punch_clock.modules.absences.domain.absence_kind import AbsenceKind


@dataclass(frozen=True, slots=True)
class ListMyAbsencesQuery:
    user_id: UUID
    kind: AbsenceKind | None
    date_from: date | None
    date_to: date | None
    page: int
    page_size: int
