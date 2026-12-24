from uuid import UUID

from punch_clock.shared.schemas import CamelModel


class ReportEmployeeDto(CamelModel):
    id: UUID
    full_name: str
    email: str
    registration_number: str | None
    department: str | None
    job_title: str | None
    is_active: bool
