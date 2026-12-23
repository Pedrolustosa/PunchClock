from dataclasses import dataclass
from uuid import UUID

from punch_clock.modules.timesheets.domain.day_coverage import DayCoverage


@dataclass(frozen=True, slots=True)
class AbsenceMark:
    id: UUID
    kind: str
    coverage: DayCoverage
