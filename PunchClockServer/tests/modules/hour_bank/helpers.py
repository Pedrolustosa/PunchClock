from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from punch_clock.modules.hour_bank.domain.entry_kind import EntryKind
from punch_clock.modules.hour_bank.domain.hour_bank_entry import HourBankEntry

TODAY = date(2026, 12, 23)
NOW = datetime(2026, 12, 23, 18, 0, tzinfo=UTC)


def make_entry(
    work_date: date,
    kind: EntryKind = EntryKind.CREDIT,
    minutes: int = 60,
    reason: str = "Saldo inicial",
    user_id: UUID | None = None,
    created_by: UUID | None = None,
    created_at: datetime = NOW,
) -> HourBankEntry:
    return HourBankEntry(
        id=uuid4(),
        user_id=user_id or uuid4(),
        work_date=work_date,
        kind=kind,
        seconds=minutes * 60,
        reason=reason,
        created_by=created_by or uuid4(),
        created_at=created_at,
    )
