from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode


@dataclass(frozen=True, slots=True)
class Dismissal:
    id: UUID
    user_id: UUID
    work_date: date
    code: InconsistencyCode
    note: str | None
    dismissed_by_id: UUID
    dismissed_by_name: str
    dismissed_at: datetime

    @property
    def key(self) -> tuple[UUID, date, InconsistencyCode]:
        return (self.user_id, self.work_date, self.code)
