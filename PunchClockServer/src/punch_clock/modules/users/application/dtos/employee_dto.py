from datetime import datetime
from uuid import UUID

from punch_clock.modules.users.application.dtos.user_dto import UserDto
from punch_clock.modules.users.domain.registration_status import RegistrationStatus


class EmployeeDto(UserDto):
    is_active: bool
    registration_number: str | None
    job_title: str | None
    department: str | None
    created_at: datetime
    manager_id: UUID | None = None
    manager_name: str | None = None
    registration_status: RegistrationStatus = RegistrationStatus.APPROVED
    anonymized_at: datetime | None = None
