from punch_clock.modules.users.application.dtos.employee_dto import EmployeeDto
from punch_clock.modules.users.application.dtos.user_dto import UserDto
from punch_clock.modules.users.domain.user import User


def to_user_dto(user: User) -> UserDto:
    return UserDto(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone_number=user.phone_number,
        roles=list(user.roles),
    )


def to_employee_dto(user: User) -> EmployeeDto:
    return EmployeeDto(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone_number=user.phone_number,
        roles=list(user.roles),
        is_active=user.is_active,
        registration_number=user.registration_number,
        job_title=user.job_title,
        department=user.department,
        created_at=user.created_at,
    )
