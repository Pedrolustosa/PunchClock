from zoneinfo import ZoneInfo

from punch_clock.modules.users.application.dtos.employee_dto import EmployeeDto
from punch_clock.modules.users.application.dtos.profile_dto import ProfileDto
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


def to_profile_dto(user: User, time_zone: ZoneInfo) -> ProfileDto:
    return ProfileDto(**to_user_dto(user).model_dump(), work_time_zone=time_zone.key)


def to_employee_dto(user: User, manager_name: str | None = None) -> EmployeeDto:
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
        manager_id=user.manager_id,
        manager_name=manager_name if user.manager_id else None,
        registration_status=user.registration_status,
        anonymized_at=user.anonymized_at,
    )
