from dataclasses import dataclass
from datetime import date
from uuid import UUID

from punch_clock.modules.hour_bank.domain.entry_kind import EntryKind


@dataclass(frozen=True, slots=True)
class CreateHourBankEntryCommand:
    user_id: UUID
    actor_id: UUID
    kind: EntryKind
    minutes: int
    work_date: date
    reason: str
