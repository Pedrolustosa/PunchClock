from punch_clock.modules.users.application.dtos.employee_dto import EmployeeDto
from punch_clock.shared.schemas import CamelModel


class PagedEmployeesResponse(CamelModel):
    items: list[EmployeeDto]
    page: int
    page_size: int
    total_items: int
    total_pages: int
