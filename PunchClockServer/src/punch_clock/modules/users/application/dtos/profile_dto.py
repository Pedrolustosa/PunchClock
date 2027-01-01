from punch_clock.modules.users.application.dtos.user_dto import UserDto


class ProfileDto(UserDto):
    work_time_zone: str
