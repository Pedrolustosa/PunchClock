from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID


@dataclass(frozen=True, slots=True)
class AuditLog:
    id: UUID
    occurred_at: datetime
    actor_id: UUID | None
    actor_name: str
    actor_email: str | None
    action: str
    entity_type: str
    entity_id: str | None
    subject_user_id: UUID | None
    subject_name: str | None
    details: dict[str, Any] = field(default_factory=dict)
