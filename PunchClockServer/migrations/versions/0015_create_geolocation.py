from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    settings = op.create_table(
        "geolocation_settings",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("mode", sa.String(length=10), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "work_sites",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("name_normalized", sa.String(length=80), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("radius_meters", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name_normalized"),
    )
    op.create_table(
        "location_acknowledgements",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("notice_version", sa.Integer(), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id"),
    )
    op.create_table(
        "punch_locations",
        sa.Column("punch_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=True),
        sa.Column("site_name", sa.String(length=80), nullable=True),
        sa.Column("distance_meters", sa.Integer(), nullable=True),
        sa.Column("accuracy_meters", sa.Integer(), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(["punch_id"], ["punches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("punch_id"),
    )
    with op.batch_alter_table("punch_locations", schema=None) as batch_op:
        batch_op.create_index(
            "ix_punch_locations_status_work_date", ["status", "work_date"], unique=False
        )
        batch_op.create_index(
            "ix_punch_locations_user_id_work_date", ["user_id", "work_date"], unique=False
        )

    op.bulk_insert(settings, [{"id": 1, "mode": "Off"}])


def downgrade() -> None:
    with op.batch_alter_table("punch_locations", schema=None) as batch_op:
        batch_op.drop_index("ix_punch_locations_user_id_work_date")
        batch_op.drop_index("ix_punch_locations_status_work_date")

    op.drop_table("punch_locations")
    op.drop_table("location_acknowledgements")
    op.drop_table("work_sites")
    op.drop_table("geolocation_settings")
