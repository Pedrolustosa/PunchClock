from collections.abc import Sequence
from datetime import date

import sqlalchemy as sa
from alembic import op

revision: str = "0019"
down_revision: str | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

EPOCH = "2000-01-01"


def schedules_table(*extra: sa.Column) -> sa.Table:
    return sa.Table(
        "work_schedules",
        sa.MetaData(),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE")),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("lunch_minutes", sa.Integer(), nullable=False),
        sa.Column("tolerance_minutes", sa.Integer(), nullable=False),
        sa.Column("work_days", sa.String(length=60), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        *extra,
    )


def upgrade() -> None:
    op.create_table(
        "month_snapshot_schedules",
        sa.Column("snapshot_id", sa.Uuid(), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("lunch_minutes", sa.Integer(), nullable=False),
        sa.Column("tolerance_minutes", sa.Integer(), nullable=False),
        sa.Column("work_days", sa.String(length=40), nullable=False),
        sa.ForeignKeyConstraint(["snapshot_id"], ["month_snapshots.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("snapshot_id", "effective_from"),
    )
    with op.batch_alter_table(
        "work_schedules", schema=None, recreate="always", copy_from=schedules_table()
    ) as batch_op:
        batch_op.add_column(
            sa.Column("effective_from", sa.Date(), nullable=False, server_default=EPOCH)
        )
        batch_op.create_primary_key("pk_work_schedules", ["user_id", "effective_from"])
        batch_op.create_index(
            "ix_work_schedules_user_id_effective_from",
            ["user_id", "effective_from"],
            unique=True,
        )
    with op.batch_alter_table("work_schedules", schema=None) as batch_op:
        batch_op.alter_column("effective_from", existing_type=sa.Date(), server_default=None)


def downgrade() -> None:
    connection = op.get_bind()
    today = date.today().isoformat()
    rows = connection.execute(
        sa.text("SELECT user_id, effective_from FROM work_schedules ORDER BY effective_from")
    ).all()
    kept: dict[str, str] = {}
    for user_id, effective_from in rows:
        if user_id not in kept or str(effective_from) <= today:
            kept[user_id] = str(effective_from)
    for user_id, effective_from in rows:
        if kept[user_id] != str(effective_from):
            connection.execute(
                sa.text(
                    "DELETE FROM work_schedules "
                    "WHERE user_id = :user_id AND effective_from = :effective_from"
                ),
                {"user_id": user_id, "effective_from": effective_from},
            )
    with op.batch_alter_table(
        "work_schedules",
        schema=None,
        recreate="always",
        copy_from=schedules_table(sa.Column("effective_from", sa.Date(), nullable=False)),
    ) as batch_op:
        batch_op.drop_column("effective_from")
        batch_op.create_primary_key("pk_work_schedules", ["user_id"])
    op.drop_table("month_snapshot_schedules")
