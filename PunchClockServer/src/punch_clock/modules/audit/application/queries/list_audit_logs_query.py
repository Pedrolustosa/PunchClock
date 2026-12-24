from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, slots=True)
class ListAuditLogsQuery:
    date_from: date | None
    date_to: date | None
    entity_type: str | None
    action: str | None
    search: str | None
    page: int
    page_size: int
