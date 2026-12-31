from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "registration_status",
                sa.String(length=10),
                server_default="Approved",
                nullable=False,
            )
        )
        batch_op.create_index(
            batch_op.f("ix_users_registration_status"), ["registration_status"], unique=False
        )


def downgrade() -> None:
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_users_registration_status"))
        batch_op.drop_column("registration_status")
