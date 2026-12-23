from datetime import date

import pytest

from punch_clock.modules.hour_bank.domain.entry_kind import EntryKind
from punch_clock.modules.hour_bank.domain.exceptions import InvalidHourBankEntryError
from tests.modules.hour_bank.helpers import make_entry

DAY = date(2026, 12, 1)


def test_credit_has_positive_signed_seconds() -> None:
    entry = make_entry(DAY, EntryKind.CREDIT, minutes=120)

    assert entry.minutes == 120
    assert entry.signed_seconds == 7200


def test_debit_has_negative_signed_seconds() -> None:
    entry = make_entry(DAY, EntryKind.DEBIT, minutes=30)

    assert entry.signed_seconds == -1800


@pytest.mark.parametrize("minutes", [0, -10, 6001])
def test_rejects_minutes_out_of_range(minutes: int) -> None:
    with pytest.raises(InvalidHourBankEntryError):
        make_entry(DAY, minutes=minutes)


def test_accepts_limits() -> None:
    assert make_entry(DAY, minutes=1).minutes == 1
    assert make_entry(DAY, minutes=6000).minutes == 6000


@pytest.mark.parametrize("reason", ["ab", "x" * 201, "  ", " padded "])
def test_rejects_invalid_reason(reason: str) -> None:
    with pytest.raises(InvalidHourBankEntryError):
        make_entry(DAY, reason=reason)
