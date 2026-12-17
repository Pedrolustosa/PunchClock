from punch_clock.modules.users.application.dtos.user_dto import UserDto
from punch_clock.shared.schemas import CamelModel


class AuthResponse(CamelModel):
    access_token: str
    refresh_token: str
    user: UserDto
