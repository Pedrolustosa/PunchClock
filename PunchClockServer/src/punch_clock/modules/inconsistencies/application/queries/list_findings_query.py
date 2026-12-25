from dataclasses import dataclass
from datetime import date
from uuid import UUID

from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode
from punch_clock.modules.inconsistencies.domain.severity import Severity
from punch_clock.shared.team_access import Actor


@dataclass(frozen=True, slots=True)
class ListFindingsQuery:
    actor: Actor
    date_from: date | None = None
    date_to: date | None = None
    user_id: UUID | None = None
    department: str | None = None
    severity: Severity | None = None
    code: InconsistencyCode | None = None
    include_dismissed: bool = False
    page: int = 1
    page_size: int = 50
