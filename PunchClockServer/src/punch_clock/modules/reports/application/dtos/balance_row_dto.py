from punch_clock.modules.reports.application.dtos.report_employee_dto import ReportEmployeeDto
from punch_clock.shared.schemas import CamelModel


class BalanceRowDto(CamelModel):
    employee: ReportEmployeeDto
    balance_seconds: int
    calculated_seconds: int
    adjustments_seconds: int
    since: str | None
