from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class GetSettingsQuery:
    user_id: UUID
