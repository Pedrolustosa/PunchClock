from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class GetEmployeeQuery:
    employee_id: UUID
