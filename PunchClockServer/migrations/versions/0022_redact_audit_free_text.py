import json
from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "0022"
down_revision: str | None = "0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BATCH_SIZE = 500

FREE_TEXT_KEYS = {
    "Absence.Created": "note",
    "Adjustment.Created": "reason",
    "Adjustment.Approved": "note",
    "Adjustment.Rejected": "note",
    "HourBankEntry.Created": "reason",
    "Inconsistency.Dismissed": "note",
    "Inconsistency.Restored": "note",
    "Employee.RegistrationRejected": "reason",
}

audit_logs = sa.table(
    "audit_logs",
    sa.column("id", sa.Uuid()),
    sa.column("action", sa.String()),
    sa.column("details", sa.Text()),
)


def redact(action: str, raw: str) -> str | None:
    details: Any = json.loads(raw)
    key = FREE_TEXT_KEYS[action]
    if not isinstance(details, dict) or key not in details:
        return None
    text = details.pop(key)
    filled = isinstance(text, str) and bool(text)
    details["hasNote"] = filled
    details["noteLength"] = len(text) if filled else 0
    return json.dumps(details, ensure_ascii=False)


def upgrade() -> None:
    connection = op.get_bind()
    last_id = None
    while True:
        query = (
            sa.select(audit_logs.c.id, audit_logs.c.action, audit_logs.c.details)
            .where(audit_logs.c.action.in_(FREE_TEXT_KEYS))
            .order_by(audit_logs.c.id)
            .limit(BATCH_SIZE)
        )
        if last_id is not None:
            query = query.where(audit_logs.c.id > last_id)
        rows = connection.execute(query).all()
        if not rows:
            break
        for row in rows:
            redacted = redact(row.action, row.details)
            if redacted is not None:
                connection.execute(
                    sa.update(audit_logs).where(audit_logs.c.id == row.id).values(details=redacted)
                )
        last_id = rows[-1].id


def downgrade() -> None:
    pass
