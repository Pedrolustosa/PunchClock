from dataclasses import dataclass
from uuid import UUID

from punch_clock.modules.users.domain.anonymization_reason import AnonymizationReason
from punch_clock.modules.users.domain.anonymization_source import AnonymizationSource


@dataclass(frozen=True, slots=True)
class AnonymizeEmployeeCommand:
    employee_id: UUID
    actor_id: UUID | None
    reason: AnonymizationReason
    source: AnonymizationSource
    override_retention: bool = False
    dry_run: bool = False
