from dataclasses import dataclass

from punch_clock.modules.users.domain.employee_status import EmployeeStatus


@dataclass(frozen=True, slots=True)
class ListEmployeesQuery:
    search: str | None
    status: EmployeeStatus
    page: int
    page_size: int
