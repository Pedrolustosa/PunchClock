from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class HolidayMark:
    id: UUID
    name: str
    kind: str
