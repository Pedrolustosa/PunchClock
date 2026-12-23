from datetime import date, datetime
from uuid import UUID

from punch_clock.modules.hour_bank.domain.entry_kind import EntryKind
from punch_clock.shared.schemas import CamelModel


class HourBankEntryDto(CamelModel):
    id: UUID
    work_date: date
    kind: EntryKind
    minutes: int
    signed_seconds: int
    reason: str
    created_by: UUID
    created_by_name: str | None
    created_at: datetime
