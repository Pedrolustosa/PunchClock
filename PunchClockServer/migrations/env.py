from alembic import context
from sqlalchemy import create_engine, pool

from punch_clock.core.config import get_settings
from punch_clock.core.database import Base, UtcDateTime
from punch_clock.modules.absences.infrastructure import models as absences_models
from punch_clock.modules.adjustments.infrastructure import models as adjustments_models
from punch_clock.modules.audit.infrastructure import models as audit_models
from punch_clock.modules.auth.infrastructure import models as auth_models
from punch_clock.modules.closures.infrastructure import models as closures_models
from punch_clock.modules.geolocation.infrastructure import models as geolocation_models
from punch_clock.modules.holidays.infrastructure import models as holidays_models
from punch_clock.modules.hour_bank.infrastructure import models as hour_bank_models
from punch_clock.modules.inconsistencies.infrastructure import models as inconsistencies_models
from punch_clock.modules.notifications.infrastructure import models as notifications_models
from punch_clock.modules.punches.infrastructure import models as punches_models
from punch_clock.modules.roles.infrastructure import models as roles_models
from punch_clock.modules.schedules.infrastructure import models as schedules_models
from punch_clock.modules.users.infrastructure import models as users_models

MODEL_MODULES = (
    absences_models,
    adjustments_models,
    audit_models,
    auth_models,
    closures_models,
    geolocation_models,
    holidays_models,
    hour_bank_models,
    inconsistencies_models,
    notifications_models,
    punches_models,
    roles_models,
    schedules_models,
    users_models,
)

target_metadata = Base.metadata
sync_url = get_settings().database_url.replace("sqlite+aiosqlite", "sqlite")


def render_item(type_: str, obj: object, autogen_context: object) -> str | bool:
    if type_ == "type" and isinstance(obj, UtcDateTime):
        return "sa.DateTime(timezone=True)"
    return False


def run_migrations_offline() -> None:
    context.configure(
        url=sync_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
        render_item=render_item,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(sync_url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,
            render_item=render_item,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
