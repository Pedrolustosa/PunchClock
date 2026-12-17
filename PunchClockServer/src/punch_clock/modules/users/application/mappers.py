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
