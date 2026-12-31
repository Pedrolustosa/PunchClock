from punch_clock.modules.schedules.application.dtos.schedule_dto import ScheduleDto


class UpsertScheduleResponse(ScheduleDto):
    affected_past_months: list[str]
