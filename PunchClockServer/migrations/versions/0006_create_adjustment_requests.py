from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "adjustment_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("kind", sa.String(length=10), nullable=False),
        sa.Column("punch_type", sa.String(length=20), nullable=True),
        sa.Column("punch_id", sa.Uuid(), nullable=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reason", sa.String(length=300), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["punch_id"], ["punches.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("adjustment_requests", schema=None) as batch_op:
        batch_op.create_index(
            "ix_adjustment_requests_user_id_status", ["user_id", "status"], unique=False
        )
        batch_op.create_index(
            "ix_adjustment_requests_user_id_work_date", ["user_id", "work_date"], unique=False
        )


def downgrade() -> None:
    with op.batch_alter_table("adjustment_requests", schema=None) as batch_op:
        batch_op.drop_index("ix_adjustment_requests_user_id_work_date")
        batch_op.drop_index("ix_adjustment_requests_user_id_status")

    op.drop_table("adjustment_requests")
