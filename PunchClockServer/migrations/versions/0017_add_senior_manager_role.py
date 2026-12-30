from collections.abc import Sequence
from uuid import uuid4

import sqlalchemy as sa
from alembic import op

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROLE = "SeniorManager"
FALLBACK = "Manager"

roles = sa.table("roles", sa.column("id", sa.Uuid()), sa.column("name", sa.String(50)))
user_roles = sa.table(
    "user_roles", sa.column("user_id", sa.Uuid()), sa.column("role_name", sa.String(50))
)


def upgrade() -> None:
    connection = op.get_bind()
    exists = connection.execute(sa.select(roles.c.id).where(roles.c.name == ROLE)).first()
    if exists is None:
        connection.execute(sa.insert(roles).values(id=uuid4(), name=ROLE))


def downgrade() -> None:
    connection = op.get_bind()
    already_managers = sa.select(user_roles.c.user_id).where(user_roles.c.role_name == FALLBACK)
    connection.execute(
        sa.update(user_roles)
        .where(user_roles.c.role_name == ROLE, user_roles.c.user_id.not_in(already_managers))
        .values(role_name=FALLBACK)
    )
    connection.execute(sa.delete(user_roles).where(user_roles.c.role_name == ROLE))
    connection.execute(sa.delete(roles).where(roles.c.name == ROLE))
