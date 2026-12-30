from collections.abc import Sequence
from uuid import uuid4

import sqlalchemy as sa
from alembic import op

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

roles = sa.table("roles", sa.column("id", sa.Uuid()), sa.column("name", sa.String(50)))
user_roles = sa.table(
    "user_roles", sa.column("user_id", sa.Uuid()), sa.column("role_name", sa.String(50))
)


def ensure_role(name: str) -> None:
    connection = op.get_bind()
    exists = connection.execute(sa.select(roles.c.id).where(roles.c.name == name)).first()
    if exists is None:
        connection.execute(sa.insert(roles).values(id=uuid4(), name=name))


def rename_role(old: str, new: str) -> None:
    connection = op.get_bind()
    ensure_role(new)
    connection.execute(
        sa.update(user_roles).where(user_roles.c.role_name == old).values(role_name=new)
    )
    connection.execute(sa.delete(roles).where(roles.c.name == old))


def upgrade() -> None:
    rename_role("User", "Employee")
    ensure_role("HR")


def downgrade() -> None:
    connection = op.get_bind()
    rename_role("Employee", "User")
    other_roles = sa.select(user_roles.c.user_id).where(user_roles.c.role_name != "HR")
    connection.execute(
        sa.insert(user_roles).from_select(
            ["user_id", "role_name"],
            sa.select(user_roles.c.user_id, sa.literal("User")).where(
                user_roles.c.role_name == "HR", user_roles.c.user_id.not_in(other_roles)
            ),
        )
    )
    connection.execute(sa.delete(user_roles).where(user_roles.c.role_name == "HR"))
    connection.execute(sa.delete(roles).where(roles.c.name == "HR"))
