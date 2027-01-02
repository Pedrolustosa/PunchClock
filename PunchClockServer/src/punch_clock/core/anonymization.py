from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.core.config import Settings
from punch_clock.core.database import SqlAlchemyUnitOfWork
from punch_clock.modules.absences.infrastructure import models as absences_models
from punch_clock.modules.absences.infrastructure.absence_activity_reader import (
    SqlAlchemyAbsenceActivityReader,
)
from punch_clock.modules.absences.infrastructure.absence_eraser import SqlAlchemyAbsenceEraser
from punch_clock.modules.adjustments.infrastructure import models as adjustments_models
from punch_clock.modules.adjustments.infrastructure.adjustment_activity_reader import (
    SqlAlchemyAdjustmentActivityReader,
)
from punch_clock.modules.adjustments.infrastructure.adjustment_eraser import (
    SqlAlchemyAdjustmentEraser,
)
from punch_clock.modules.adjustments.infrastructure.adjustment_repository import (
    SqlAlchemyAdjustmentRepository,
)
from punch_clock.modules.audit.application.services.audit_logger_service import (
    AuditLoggerService,
)
from punch_clock.modules.audit.infrastructure import models as audit_models
from punch_clock.modules.audit.infrastructure.audit_activity_reader import (
    SqlAlchemyAuditActivityReader,
)
from punch_clock.modules.audit.infrastructure.audit_eraser import SqlAlchemyAuditEraser
from punch_clock.modules.audit.infrastructure.audit_log_repository import (
    SqlAlchemyAuditLogRepository,
)
from punch_clock.modules.auth.infrastructure import models as auth_models
from punch_clock.modules.auth.infrastructure.argon2_password_hasher import Argon2PasswordHasher
from punch_clock.modules.auth.infrastructure.auth_attempt_eraser import (
    SqlAlchemyAuthAttemptEraser,
)
from punch_clock.modules.auth.infrastructure.refresh_token_eraser import (
    SqlAlchemyRefreshTokenEraser,
)
from punch_clock.modules.closures.infrastructure import models as closures_models
from punch_clock.modules.closures.infrastructure.sqlalchemy_month_lock import SqlAlchemyMonthLock
from punch_clock.modules.geolocation.infrastructure import models as geolocation_models
from punch_clock.modules.geolocation.infrastructure.location_acknowledgement_eraser import (
    SqlAlchemyLocationAcknowledgementEraser,
)
from punch_clock.modules.geolocation.infrastructure.punch_location_eraser import (
    SqlAlchemyPunchLocationEraser,
)
from punch_clock.modules.holidays.infrastructure import models as holidays_models
from punch_clock.modules.hour_bank.infrastructure import models as hour_bank_models
from punch_clock.modules.hour_bank.infrastructure.hour_bank_activity_reader import (
    SqlAlchemyHourBankActivityReader,
)
from punch_clock.modules.hour_bank.infrastructure.hour_bank_entry_eraser import (
    SqlAlchemyHourBankEntryEraser,
)
from punch_clock.modules.inconsistencies.infrastructure import models as inconsistencies_models
from punch_clock.modules.inconsistencies.infrastructure.dismissal_eraser import (
    SqlAlchemyDismissalEraser,
)
from punch_clock.modules.notifications.infrastructure import models as notifications_models
from punch_clock.modules.notifications.infrastructure.notification_eraser import (
    SqlAlchemyNotificationEraser,
)
from punch_clock.modules.punches.infrastructure import models as punches_models
from punch_clock.modules.punches.infrastructure.punch_activity_reader import (
    SqlAlchemyPunchActivityReader,
)
from punch_clock.modules.roles.infrastructure import models as roles_models
from punch_clock.modules.schedules.infrastructure import models as schedules_models
from punch_clock.modules.users.application.handlers.anonymize_employee_handler import (
    AnonymizeEmployeeHandler,
)
from punch_clock.modules.users.infrastructure import models as users_models
from punch_clock.modules.users.infrastructure.user_eraser import SqlAlchemyUserEraser
from punch_clock.modules.users.infrastructure.user_repository import SqlAlchemyUserRepository
from punch_clock.shared.clock import Clock
from punch_clock.shared.personal_data import PersonalDataEraser, UserActivityReader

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


def personal_data_erasers(session: AsyncSession, clock: Clock) -> list[PersonalDataEraser]:
    users = SqlAlchemyUserRepository(session)
    return [
        SqlAlchemyRefreshTokenEraser(session),
        SqlAlchemyAuthAttemptEraser(session, users),
        SqlAlchemyNotificationEraser(session, SqlAlchemyAdjustmentRepository(session)),
        SqlAlchemyLocationAcknowledgementEraser(session),
        SqlAlchemyPunchLocationEraser(session),
        SqlAlchemyAbsenceEraser(session),
        SqlAlchemyAdjustmentEraser(session),
        SqlAlchemyHourBankEntryEraser(session),
        SqlAlchemyDismissalEraser(session),
        SqlAlchemyAuditEraser(session, users),
        SqlAlchemyUserEraser(session, Argon2PasswordHasher(), clock),
    ]


def user_activity_readers(session: AsyncSession, time_zone: ZoneInfo) -> list[UserActivityReader]:
    return [
        SqlAlchemyPunchActivityReader(session),
        SqlAlchemyAbsenceActivityReader(session),
        SqlAlchemyAdjustmentActivityReader(session),
        SqlAlchemyHourBankActivityReader(session),
        SqlAlchemyAuditActivityReader(session, time_zone),
    ]


def build_anonymize_employee_handler(
    session: AsyncSession, settings: Settings, clock: Clock, min_days: int | None = None
) -> AnonymizeEmployeeHandler:
    users = SqlAlchemyUserRepository(session)
    time_zone = ZoneInfo(settings.work_time_zone)
    return AnonymizeEmployeeHandler(
        users,
        user_activity_readers(session, time_zone),
        SqlAlchemyMonthLock(session),
        personal_data_erasers(session, clock),
        SqlAlchemyUnitOfWork(session),
        AuditLoggerService(users, SqlAlchemyAuditLogRepository(session), clock),
        clock,
        time_zone,
        settings.anonymization_min_days if min_days is None else min_days,
    )
