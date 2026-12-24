from dataclasses import dataclass
from datetime import date
from uuid import UUID


@dataclass(frozen=True, slots=True)
class EmployeeDay:
    day: date
    weekday: str
    user_id: UUID
    full_name: str
    expected_seconds: int
    late_seconds: int
    early_leave_seconds: int
    is_unjustified_absence: bool
    is_incomplete: bool
