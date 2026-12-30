from datetime import UTC, date, datetime, time
from uuid import UUID

from punch_clock.modules.audit.domain.json_safe import to_json_safe
from punch_clock.modules.punches.domain.punch_type import PunchType

ID = UUID("12345678-1234-5678-1234-567812345678")


def test_converts_dates_times_and_uuids_to_text() -> None:
    assert to_json_safe(datetime(2026, 12, 24, 15, 30, tzinfo=UTC)) == "2026-12-24T15:30:00+00:00"
    assert to_json_safe(date(2026, 12, 24)) == "2026-12-24"
    assert to_json_safe(time(8, 0)) == "08:00:00"
    assert to_json_safe(ID) == "12345678-1234-5678-1234-567812345678"


def test_keeps_simple_values() -> None:
    assert [to_json_safe(value) for value in (None, True, 3, 1.5, "texto")] == [
        None,
        True,
        3,
        1.5,
        "texto",
    ]


def test_converts_enums_to_their_values() -> None:
    assert to_json_safe(PunchType.EXIT) == "Exit"


def test_converts_nested_lists_and_dicts() -> None:
    value = {
        "day": [{"type": PunchType.ENTRY, "punchedAt": datetime(2026, 12, 1, 11, tzinfo=UTC)}],
        "ids": (ID,),
        "changes": {"roles": [["Employee"], ["Admin", "Employee"]]},
        1: date(2026, 1, 2),
    }

    assert to_json_safe(value) == {
        "day": [{"type": "Entry", "punchedAt": "2026-12-01T11:00:00+00:00"}],
        "ids": ["12345678-1234-5678-1234-567812345678"],
        "changes": {"roles": [["Employee"], ["Admin", "Employee"]]},
        "1": "2026-01-02",
    }
