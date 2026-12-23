from punch_clock.modules.schedules.application.dtos.schedule_dto import ScheduleDto
from punch_clock.modules.users.application.dtos.user_dto import UserDto
from punch_clock.shared.schemas import CamelModel


class EmployeeScheduleDto(CamelModel):
    user: UserDto
    schedule: ScheduleDto
