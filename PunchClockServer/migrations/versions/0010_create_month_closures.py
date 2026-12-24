from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "month_closures",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("month", sa.String(length=7), nullable=False),
        sa.Column("closed_by", sa.Uuid(), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["closed_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("month_closures", schema=None) as batch_op:
        batch_op.create_index("ix_month_closures_month", ["month"], unique=True)

    op.create_table(
        "month_snapshots",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("closure_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("expected_seconds", sa.Integer(), nullable=False),
        sa.Column("worked_seconds", sa.Integer(), nullable=False),
        sa.Column("balance_seconds", sa.Integer(), nullable=False),
        sa.Column("overtime_seconds", sa.Integer(), nullable=False),
        sa.Column("deficit_seconds", sa.Integer(), nullable=False),
        sa.Column("late_seconds", sa.Integer(), nullable=False),
        sa.Column("early_leave_seconds", sa.Integer(), nullable=False),
        sa.Column("counted_days", sa.Integer(), nullable=False),
        sa.Column("days_with_records", sa.Integer(), nullable=False),
        sa.Column("incomplete_days", sa.Integer(), nullable=False),
        sa.Column("absence_days", sa.Integer(), nullable=False),
        sa.Column("unjustified_absence_days", sa.Integer(), nullable=False),
        sa.Column("holiday_days", sa.Integer(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("lunch_minutes", sa.Integer(), nullable=False),
        sa.Column("tolerance_minutes", sa.Integer(), nullable=False),
        sa.Column("work_days", sa.String(length=40), nullable=False),
        sa.ForeignKeyConstraint(["closure_id"], ["month_closures.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("month_snapshots", schema=None) as batch_op:
        batch_op.create_index(
            "ix_month_snapshots_closure_id_user_id", ["closure_id", "user_id"], unique=True
        )


def downgrade() -> None:
    with op.batch_alter_table("month_snapshots", schema=None) as batch_op:
        batch_op.drop_index("ix_month_snapshots_closure_id_user_id")

    op.drop_table("month_snapshots")
    with op.batch_alter_table("month_closures", schema=None) as batch_op:
        batch_op.drop_index("ix_month_closures_month")

    op.drop_table("month_closures")
