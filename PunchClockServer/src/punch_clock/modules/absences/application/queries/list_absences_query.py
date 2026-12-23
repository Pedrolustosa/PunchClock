from dataclasses import dataclass
from datetime import date
from uuid import UUID

from punch_clock.modules.absences.domain.absence_kind import AbsenceKind


@dataclass(frozen=True, slots=True)
class ListAbsencesQuery:
    user_id: UUID | None
    kind: AbsenceKind | None
    date_from: date | None
    date_to: date | None
    search: str | None
    page: int
    page_size: int
