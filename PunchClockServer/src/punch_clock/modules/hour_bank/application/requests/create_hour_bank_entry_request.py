from datetime import date
from typing import Annotated

from pydantic import Field, StringConstraints

from punch_clock.modules.hour_bank.domain.entry_kind import EntryKind
from punch_clock.modules.hour_bank.domain.hour_bank_entry import (
    MAX_MINUTES,
    MAX_REASON_LENGTH,
    MIN_MINUTES,
    MIN_REASON_LENGTH,
)
from punch_clock.shared.schemas import CamelModel

Reason = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=MIN_REASON_LENGTH,
        max_length=MAX_REASON_LENGTH,
    ),
]


class CreateHourBankEntryRequest(CamelModel):
    kind: EntryKind
    minutes: int = Field(ge=MIN_MINUTES, le=MAX_MINUTES)
    work_date: date
    reason: Reason
