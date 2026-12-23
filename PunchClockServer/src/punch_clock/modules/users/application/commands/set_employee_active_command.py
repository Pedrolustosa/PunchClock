from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class SetEmployeeActiveCommand:
    employee_id: UUID
    actor_id: UUID
    is_active: bool
