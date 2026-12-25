from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "inconsistency_dismissals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("note", sa.String(length=200), nullable=True),
        sa.Column("dismissed_by_id", sa.Uuid(), nullable=False),
        sa.Column("dismissed_by_name", sa.String(length=150), nullable=False),
        sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("inconsistency_dismissals", schema=None) as batch_op:
        batch_op.create_index(
            "ux_inconsistency_dismissals_user_id_work_date_code",
            ["user_id", "work_date", "code"],
            unique=True,
        )


def downgrade() -> None:
    with op.batch_alter_table("inconsistency_dismissals", schema=None) as batch_op:
        batch_op.drop_index("ux_inconsistency_dismissals_user_id_work_date_code")

    op.drop_table("inconsistency_dismissals")
