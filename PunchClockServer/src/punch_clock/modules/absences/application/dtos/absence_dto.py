from datetime import date, datetime
from uuid import UUID

from punch_clock.modules.absences.application.dtos.absence_employee_dto import (
    AbsenceEmployeeDto,
)
from punch_clock.modules.absences.domain.absence_kind import AbsenceKind
from punch_clock.shared.schemas import CamelModel


class AbsenceDto(CamelModel):
    id: UUID
    user_id: UUID
    kind: AbsenceKind
    start_date: date
    end_date: date
    total_days: int
    note: str | None
    created_at: datetime
    employee: AbsenceEmployeeDto
