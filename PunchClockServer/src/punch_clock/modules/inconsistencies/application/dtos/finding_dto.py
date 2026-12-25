from datetime import date, datetime
from uuid import UUID

from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode
from punch_clock.modules.inconsistencies.domain.severity import Severity
from punch_clock.shared.schemas import CamelModel


class FindingDto(CamelModel):
    user_id: UUID
    employee_name: str
    department: str | None
    work_date: date
    code: InconsistencyCode
    severity: Severity
    facts: dict[str, str | int]
    dismissed: bool
    dismissed_at: datetime | None
    dismissed_by_name: str | None
    note: str | None
