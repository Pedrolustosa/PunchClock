import datetime

from punch_clock.modules.reports.application.dtos.report_employee_dto import ReportEmployeeDto
from punch_clock.modules.reports.domain.occurrences import OccurrenceType
from punch_clock.shared.schemas import CamelModel


class OccurrenceDto(CamelModel):
    date: datetime.date
    weekday: str
    employee: ReportEmployeeDto
    type: OccurrenceType
    value_seconds: int | None
