from punch_clock.modules.schedules.application.dtos.schedule_version_dto import (
    ScheduleVersionDto,
)
from punch_clock.shared.schemas import CamelModel


class ScheduleHistoryResponse(CamelModel):
    items: list[ScheduleVersionDto]
