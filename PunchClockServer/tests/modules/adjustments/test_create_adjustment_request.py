from uuid import uuid4

import pytest
from pydantic import ValidationError

from punch_clock.modules.adjustments.application.requests.create_adjustment_request import (
    CreateAdjustmentRequest,
)
from punch_clock.modules.adjustments.domain.adjustment_kind import AdjustmentKind

PUNCH_ID = str(uuid4())


def build(**fields: object) -> CreateAdjustmentRequest:
    return CreateAdjustmentRequest.model_validate(
        {"workDate": "2026-12-10", "reason": "Esqueci de bater", **fields}
    )


def test_add_is_accepted() -> None:
    request = build(kind="Add", punchType="Exit", requestedTime="17:05")

    assert request.kind == AdjustmentKind.ADD
    assert request.requested_wall_time is not None
    assert request.requested_wall_time.isoformat() == "17:05:00"


@pytest.mark.parametrize(
    "fields",
    [
        {"kind": "Add", "requestedTime": "17:00"},
        {"kind": "Add", "punchType": "Exit"},
        {"kind": "Add", "punchType": "Exit", "requestedTime": "17:00", "punchId": PUNCH_ID},
        {"kind": "Change", "requestedTime": "08:00"},
        {"kind": "Change", "punchId": PUNCH_ID},
        {"kind": "Change", "punchId": PUNCH_ID, "requestedTime": "08:00", "punchType": "Entry"},
        {"kind": "Remove"},
        {"kind": "Remove", "punchId": PUNCH_ID, "requestedTime": "08:00"},
        {"kind": "Remove", "punchId": PUNCH_ID, "punchType": "Entry"},
    ],
)
def test_rejects_fields_outside_kind(fields: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        build(**fields)


def test_change_and_remove_are_accepted() -> None:
    assert build(kind="Change", punchId=PUNCH_ID, requestedTime="08:00").punch_id is not None
    assert build(kind="Remove", punchId=PUNCH_ID).requested_wall_time is None


@pytest.mark.parametrize("value", ["00:00", "08:00", "23:59"])
def test_accepts_strict_time(value: str) -> None:
    assert build(kind="Add", punchType="Entry", requestedTime=value).requested_time == value


@pytest.mark.parametrize("value", ["8:00", "24:00", "08:00:00", "08:60", "0800", ""])
def test_rejects_invalid_time(value: str) -> None:
    with pytest.raises(ValidationError):
        build(kind="Add", punchType="Entry", requestedTime=value)


@pytest.mark.parametrize("reason", ["abcd", "x" * 301, "  abc  "])
def test_rejects_invalid_reason(reason: str) -> None:
    with pytest.raises(ValidationError):
        build(kind="Remove", punchId=PUNCH_ID, reason=reason)


def test_trims_reason() -> None:
    request = build(kind="Remove", punchId=PUNCH_ID, reason="  Batida duplicada  ")

    assert request.reason == "Batida duplicada"


def test_rejects_unknown_kind() -> None:
    with pytest.raises(ValidationError):
        build(kind="Move", punchId=PUNCH_ID)
