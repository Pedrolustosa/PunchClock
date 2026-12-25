from dataclasses import dataclass, field
from datetime import date
from uuid import UUID

from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode
from punch_clock.modules.inconsistencies.domain.severity import Severity

FindingFacts = dict[str, str | int]


@dataclass(frozen=True, slots=True)
class Finding:
    user_id: UUID
    work_date: date
    code: InconsistencyCode
    severity: Severity
    facts: FindingFacts = field(default_factory=dict)

    @property
    def key(self) -> tuple[UUID, date, InconsistencyCode]:
        return (self.user_id, self.work_date, self.code)
