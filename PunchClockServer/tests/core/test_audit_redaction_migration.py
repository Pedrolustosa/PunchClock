import json
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from tests.core.test_registration_migration import alembic

COLUMNS = "id, occurred_at, actor_name, action, entity_type, details"

LEGACY = [
    (
        "Absence.Created",
        {"kind": "MedicalCertificate", "startDate": "2026-05-04", "note": "CID F32"},
    ),
    ("Adjustment.Created", {"kind": "Add", "workDate": "2026-05-04", "reason": "Esqueci"}),
    ("Adjustment.Approved", {"kind": "Add", "note": "Ok", "dayBefore": [], "dayAfter": []}),
    ("Adjustment.Rejected", {"kind": "Add", "workDate": "2026-05-04", "note": None}),
    ("HourBankEntry.Created", {"kind": "Debit", "minutes": 90, "reason": "Folga"}),
    ("Inconsistency.Dismissed", {"code": "LongDay", "severity": "Warning", "note": "Plantão"}),
    ("Inconsistency.Restored", {"code": "LongDay", "note": ""}),
    ("Employee.RegistrationRejected", {"email": "novo@empresa.com", "reason": "Não é da casa"}),
    ("Auth.LoginFailed", {"reason": "InvalidCredentials", "emailHash": "abcd"}),
    ("Holiday.Created", {"name": "Natal", "note": "untouched"}),
]

BULK = 1100


def insert(database: Path, events: list[tuple[str, dict]]) -> list[str]:
    ids = [uuid4().hex for _ in events]
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.executemany(
            f"INSERT INTO audit_logs ({COLUMNS}) VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    id_,
                    "2026-05-04 10:00:00",
                    "Sistema",
                    action,
                    action.split(".")[0],
                    json.dumps(details, ensure_ascii=False),
                )
                for id_, (action, details) in zip(ids, events, strict=True)
            ],
        )
    return ids


def details(database: Path) -> dict[str, dict]:
    with closing(sqlite3.connect(database)) as connection, connection:
        stored = connection.execute("SELECT id, details FROM audit_logs").fetchall()
    return {id_: json.loads(raw) for id_, raw in stored}


def test_free_text_becomes_indicators_and_a_second_run_changes_nothing(tmp_path: Path) -> None:
    database = tmp_path / "migration.db"
    alembic(database, "upgrade", "0021")
    ids = insert(database, LEGACY)
    bulk = insert(
        database, [("Inconsistency.Dismissed", {"code": "LongDay", "note": "x" * 9})] * BULK
    )

    alembic(database, "upgrade", "head")

    stored = details(database)
    by_action = {action: stored[id_] for id_, (action, _) in zip(ids, LEGACY, strict=True)}
    assert by_action == {
        "Absence.Created": {
            "kind": "MedicalCertificate",
            "startDate": "2026-05-04",
            "hasNote": True,
            "noteLength": 7,
        },
        "Adjustment.Created": {
            "kind": "Add",
            "workDate": "2026-05-04",
            "hasNote": True,
            "noteLength": 7,
        },
        "Adjustment.Approved": {
            "kind": "Add",
            "dayBefore": [],
            "dayAfter": [],
            "hasNote": True,
            "noteLength": 2,
        },
        "Adjustment.Rejected": {
            "kind": "Add",
            "workDate": "2026-05-04",
            "hasNote": False,
            "noteLength": 0,
        },
        "HourBankEntry.Created": {"kind": "Debit", "minutes": 90, "hasNote": True, "noteLength": 5},
        "Inconsistency.Dismissed": {
            "code": "LongDay",
            "severity": "Warning",
            "hasNote": True,
            "noteLength": 7,
        },
        "Inconsistency.Restored": {"code": "LongDay", "hasNote": False, "noteLength": 0},
        "Employee.RegistrationRejected": {
            "email": "novo@empresa.com",
            "hasNote": True,
            "noteLength": 13,
        },
        "Auth.LoginFailed": {"reason": "InvalidCredentials", "emailHash": "abcd"},
        "Holiday.Created": {"name": "Natal", "note": "untouched"},
    }
    assert all(stored[id_] == {"code": "LongDay", "hasNote": True, "noteLength": 9} for id_ in bulk)

    alembic(database, "downgrade", "0021")
    assert details(database) == stored
    alembic(database, "upgrade", "head")

    assert details(database) == stored
