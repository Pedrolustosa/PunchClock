from dataclasses import dataclass

from punch_clock.modules.users.domain.employee_status import EmployeeStatus


@dataclass(frozen=True, slots=True)
class EmployeeFilter:
    status: EmployeeStatus = EmployeeStatus.ALL
    department: str | None = None
    search: str | None = None
