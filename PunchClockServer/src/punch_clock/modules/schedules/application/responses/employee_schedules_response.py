from punch_clock.modules.schedules.application.dtos.employee_schedule_dto import (
    EmployeeScheduleDto,
)
from punch_clock.shared.schemas import CamelModel


class EmployeeSchedulesResponse(CamelModel):
    items: list[EmployeeScheduleDto]
