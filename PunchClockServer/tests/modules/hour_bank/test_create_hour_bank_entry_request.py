from datetime import date

import pytest
from pydantic import ValidationError

from punch_clock.modules.hour_bank.application.requests.create_hour_bank_entry_request import (
    CreateHourBankEntryRequest,
)
from punch_clock.modules.hour_bank.domain.entry_kind import EntryKind


def payload(**overrides: object) -> dict[str, object]:
    return {
        "kind": "Credit",
        "minutes": 120,
        "workDate": "2026-12-01",
        "reason": "Saldo inicial",
        **overrides,
    }


def test_parses_and_trims_reason() -> None:
    request = CreateHourBankEntryRequest.model_validate(payload(reason="  Saldo inicial  "))

    assert request.kind == EntryKind.CREDIT
    assert request.minutes == 120
    assert request.work_date == date(2026, 12, 1)
    assert request.reason == "Saldo inicial"


def test_rejects_unknown_kind() -> None:
    with pytest.raises(ValidationError):
        CreateHourBankEntryRequest.model_validate(payload(kind="Bonus"))


@pytest.mark.parametrize("minutes", [0, -1, 6001])
def test_rejects_minutes_out_of_range(minutes: int) -> None:
    with pytest.raises(ValidationError):
        CreateHourBankEntryRequest.model_validate(payload(minutes=minutes))


@pytest.mark.parametrize("reason", ["  ab  ", "x" * 201])
def test_rejects_invalid_reason(reason: str) -> None:
    with pytest.raises(ValidationError):
        CreateHourBankEntryRequest.model_validate(payload(reason=reason))
