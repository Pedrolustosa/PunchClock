from datetime import datetime

from punch_clock.modules.users.application.dtos.user_dto import UserDto


class EmployeeDto(UserDto):
    is_active: bool
    registration_number: str | None
    job_title: str | None
    department: str | None
    created_at: datetime
