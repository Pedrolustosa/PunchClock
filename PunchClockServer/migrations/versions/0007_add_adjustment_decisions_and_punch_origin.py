from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DECIDED_BY_FOREIGN_KEY = "fk_adjustment_requests_decided_by_users"


def upgrade() -> None:
    with op.batch_alter_table("adjustment_requests", schema=None) as batch_op:
        batch_op.add_column(sa.Column("decided_by", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("decision_note", sa.String(length=300), nullable=True))
        batch_op.create_foreign_key(DECIDED_BY_FOREIGN_KEY, "users", ["decided_by"], ["id"])

    with op.batch_alter_table("punches", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("origin", sa.String(length=12), server_default="Clock", nullable=False)
        )


def downgrade() -> None:
    with op.batch_alter_table("punches", schema=None) as batch_op:
        batch_op.drop_column("origin")

    with op.batch_alter_table("adjustment_requests", schema=None) as batch_op:
        batch_op.drop_constraint(DECIDED_BY_FOREIGN_KEY, type_="foreignkey")
        batch_op.drop_column("decision_note")
        batch_op.drop_column("decided_at")
        batch_op.drop_column("decided_by")
