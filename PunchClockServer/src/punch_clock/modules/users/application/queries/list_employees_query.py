from dataclasses import dataclass, field
from uuid import UUID

from punch_clock.modules.users.domain.employee_status import EmployeeStatus
from punch_clock.modules.users.domain.registration_status import RegistrationStatus
from punch_clock.shared.team_access import Actor


@dataclass(frozen=True, slots=True)
class ListEmployeesQuery:
    search: str | None
    status: EmployeeStatus
    page: int
    page_size: int
    manager_id: UUID | None = None
    registration_status: RegistrationStatus = RegistrationStatus.APPROVED
    include_anonymized: bool = False
    actor: Actor = field(kw_only=True)
