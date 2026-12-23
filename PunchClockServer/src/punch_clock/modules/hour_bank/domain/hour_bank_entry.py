from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from punch_clock.modules.hour_bank.domain.entry_kind import EntryKind
from punch_clock.modules.hour_bank.domain.exceptions import InvalidHourBankEntryError

MIN_MINUTES = 1
MAX_MINUTES = 6000
MIN_REASON_LENGTH = 3
MAX_REASON_LENGTH = 200


@dataclass(frozen=True, slots=True)
class HourBankEntry:
    id: UUID
    user_id: UUID
    work_date: date
    kind: EntryKind
    seconds: int
    reason: str
    created_by: UUID
    created_at: datetime

    def __post_init__(self) -> None:
        if self.seconds % 60 != 0 or not MIN_MINUTES <= self.minutes <= MAX_MINUTES:
            raise InvalidHourBankEntryError(
                f"The amount must be between {MIN_MINUTES} and {MAX_MINUTES} minutes."
            )
        if self.reason != self.reason.strip() or not (
            MIN_REASON_LENGTH <= len(self.reason) <= MAX_REASON_LENGTH
        ):
            raise InvalidHourBankEntryError(
                f"The reason must have between {MIN_REASON_LENGTH} and "
                f"{MAX_REASON_LENGTH} characters."
            )

    @property
    def minutes(self) -> int:
        return self.seconds // 60

    @property
    def signed_seconds(self) -> int:
        return self.seconds if self.kind == EntryKind.CREDIT else -self.seconds
