from punch_clock.shared.schemas import CamelModel


class ReportFiltersResponse(CamelModel):
    departments: list[str]
