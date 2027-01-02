import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from punch_clock.core.anonymization import (
    build_anonymize_employee_handler,
    personal_data_erasers,
    user_activity_readers,
)
from punch_clock.core.config import get_settings
from punch_clock.core.database import SqlAlchemyUnitOfWork
from punch_clock.modules.adjustments.infrastructure.models import AdjustmentRequestModel
from punch_clock.modules.audit.application.services.audit_logger_service import (
    AuditLoggerService,
)
from punch_clock.modules.audit.infrastructure.audit_log_repository import (
    SqlAlchemyAuditLogRepository,
)
from punch_clock.modules.audit.infrastructure.models import AuditLogModel
from punch_clock.modules.auth.infrastructure.models import RefreshTokenModel
from punch_clock.modules.closures.infrastructure.sqlalchemy_month_lock import SqlAlchemyMonthLock
from punch_clock.modules.users.application.commands.anonymize_employee_command import (
    AnonymizeEmployeeCommand,
)
from punch_clock.modules.users.application.handlers.anonymize_employee_handler import (
    AnonymizeEmployeeHandler,
)
from punch_clock.modules.users.domain.anonymization import anonymized_name
from punch_clock.modules.users.domain.anonymization_reason import AnonymizationReason
from punch_clock.modules.users.domain.anonymization_source import AnonymizationSource
from punch_clock.modules.users.domain.exceptions import (
    AnonymizationActiveUserError,
    AnonymizationOpenMonthsError,
    AnonymizationOverrideNotAllowedError,
    AnonymizationPendingAdjustmentsError,
    AnonymizationPendingRegistrationError,
    AnonymizationRetentionError,
    CannotAnonymizeSelfError,
    UserAnonymizedError,
    UserNotFoundError,
)
from punch_clock.modules.users.domain.registration_status import RegistrationStatus
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.infrastructure.user_repository import SqlAlchemyUserRepository
from punch_clock.shared.personal_data import ErasureReport
from tests.fakes import FixedClock
from tests.modules.users.personal_data_seed import (
    ADMIN,
    DONE,
    HR,
    MANAGER,
    MARKER,
    OTHER,
    WORK_DAY,
    audit,
    former_employee,
    seed_work,
)
from tests.sql_database import sql_sessions

NOW = datetime(2030, 6, 15, 12, tzinfo=UTC)
RETENTION = AnonymizationReason.RETENTION_ELAPSED
REQUEST = AnonymizationReason.DATA_SUBJECT_REQUEST
ANA = former_employee()


@asynccontextmanager
async def world(
    ana: User = ANA, with_closure: bool = True
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    async with sql_sessions(ADMIN, HR, MANAGER, OTHER, ana) as factory:
        async with factory() as session:
            await seed_work(session, ana, with_closure)
            await session.commit()
        yield factory


async def anonymize(
    factory: async_sessionmaker[AsyncSession],
    user_id: UUID = ANA.id,
    actor_id: UUID | None = ADMIN.id,
    reason: AnonymizationReason = RETENTION,
    override: bool = False,
    now: datetime = NOW,
    min_days: int | None = None,
    dry_run: bool = False,
):
    async with factory() as session:
        handler = build_anonymize_employee_handler(
            session, get_settings(), FixedClock(now), min_days
        )
        return await handler.handle(
            AnonymizeEmployeeCommand(
                employee_id=user_id,
                actor_id=actor_id,
                reason=reason,
                source=AnonymizationSource.API,
                override_retention=override,
                dry_run=dry_run,
            )
        )


async def stored_user(factory, user_id: UUID = ANA.id) -> User:
    async with factory() as session:
        user = await SqlAlchemyUserRepository(session).get_by_id(user_id)
    assert user is not None
    return user


async def anonymization_events(factory) -> list[AuditLogModel]:
    async with factory() as session:
        return list(
            await session.scalars(
                select(AuditLogModel).where(AuditLogModel.action == "Employee.Anonymized")
            )
        )


async def test_anonymization_reports_rows_per_table() -> None:
    async with world() as factory:
        result = await anonymize(factory)

        assert result.retention_overridden is False
        assert result.anonymized_at == NOW
        assert result.tables == {
            "refresh_tokens": 1,
            "auth_attempts": 1,
            "notifications": 2,
            "location_acknowledgements": 1,
            "punch_locations": 2,
            "absences": 1,
            "adjustment_requests": 1,
            "hour_bank_entries": 1,
            "inconsistency_dismissals": 2,
            "audit_logs": 6,
            "users": 1,
        }
        user = await stored_user(factory)
        assert user.full_name == anonymized_name(ANA.id)
        assert user.email == f"anonymized-{ANA.id}@anonymized.invalid"
        assert (user.phone_number, user.registration_number, user.job_title) == (None,) * 3
        assert user.department == "Financeiro"
        assert user.manager_id == MANAGER.id
        assert user.roles == ANA.roles
        assert user.is_active is False
        assert user.session_version == ANA.session_version + 1
        assert user.anonymized_at == NOW
        assert user.password_hash != ANA.password_hash


async def test_active_employee_is_refused() -> None:
    async with world(replace(ANA, is_active=True)) as factory:
        with pytest.raises(AnonymizationActiveUserError):
            await anonymize(factory)


async def test_pending_registration_is_refused() -> None:
    pending = replace(ANA, registration_status=RegistrationStatus.PENDING)
    async with world(pending) as factory:
        with pytest.raises(AnonymizationPendingRegistrationError):
            await anonymize(factory)


async def test_rejected_registration_is_accepted() -> None:
    rejected = replace(ANA, registration_status=RegistrationStatus.REJECTED)
    async with world(rejected) as factory:
        result = await anonymize(factory)

    assert result.tables["users"] == 1


async def test_open_months_with_activity_are_listed() -> None:
    async with world(with_closure=False) as factory:
        with pytest.raises(AnonymizationOpenMonthsError) as raised:
            await anonymize(factory)

    assert raised.value.params == {"months": "2020-01"}


async def test_pending_adjustment_is_refused() -> None:
    async with world() as factory:
        async with factory() as session:
            session.add(
                AdjustmentRequestModel(
                    id=uuid4(),
                    user_id=ANA.id,
                    work_date=WORK_DAY,
                    kind="Add",
                    punch_type="Exit",
                    requested_at=DONE,
                    reason="Pendente",
                    status="Pending",
                    created_at=DONE,
                    updated_at=DONE,
                )
            )
            await session.commit()

        with pytest.raises(AnonymizationPendingAdjustmentsError):
            await anonymize(factory)


async def test_repeating_is_refused() -> None:
    async with world() as factory:
        await anonymize(factory)

        with pytest.raises(UserAnonymizedError):
            await anonymize(factory)


async def test_admin_cannot_anonymize_themselves() -> None:
    async with world() as factory:
        with pytest.raises(CannotAnonymizeSelfError):
            await anonymize(factory, actor_id=ANA.id)


async def test_unknown_employee_is_not_found() -> None:
    async with world() as factory:
        with pytest.raises(UserNotFoundError):
            await anonymize(factory, user_id=uuid4())


async def test_recent_activity_is_refused_with_the_period() -> None:
    async with world() as factory:
        with pytest.raises(AnonymizationRetentionError) as raised:
            await anonymize(factory, now=DONE + timedelta(days=100))

    assert raised.value.params == {"minDays": 1825, "lastActivity": "2020-02-01"}


async def test_last_activity_is_the_work_date_of_the_event() -> None:
    late_evening = datetime(2030, 6, 15, 2, tzinfo=UTC)
    async with world() as factory:
        async with factory() as session:
            session.add(audit("Employee.Deactivated", ADMIN, ANA, {}, late_evening))
            await session.commit()
        with pytest.raises(AnonymizationRetentionError) as raised:
            await anonymize(factory)

    assert raised.value.params == {"minDays": 1825, "lastActivity": "2030-06-14"}


async def test_override_without_a_data_subject_request_is_refused() -> None:
    async with world() as factory:
        with pytest.raises(AnonymizationOverrideNotAllowedError):
            await anonymize(
                factory, now=DONE + timedelta(days=100), override=True, reason=RETENTION
            )


async def test_data_subject_request_overrides_the_period_and_is_audited() -> None:
    async with world() as factory:
        result = await anonymize(
            factory, now=DONE + timedelta(days=100), override=True, reason=REQUEST
        )

        [event] = await anonymization_events(factory)

    assert result.retention_overridden is True
    details = json.loads(event.details)
    assert details["retentionOverridden"] is True
    assert details["reasonCode"] == "DataSubjectRequest"


async def test_zero_days_setting_removes_the_period(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANONYMIZATION_MIN_DAYS", "0")
    get_settings.cache_clear()
    async with world() as factory:
        result = await anonymize(factory, now=DONE + timedelta(days=2))

    assert result.retention_overridden is False


async def test_event_names_the_source_and_tables_only() -> None:
    async with world() as factory:
        result = await anonymize(factory)
        [event] = await anonymization_events(factory)

    assert event.actor_id == ADMIN.id
    assert event.subject_user_id == ANA.id
    assert event.subject_name == anonymized_name(ANA.id)
    assert json.loads(event.details) == {
        "reasonCode": "RetentionElapsed",
        "retentionOverridden": False,
        "source": "Api",
        "tables": result.tables,
    }
    assert MARKER not in event.details.casefold()


async def test_dry_run_changes_nothing() -> None:
    async with world() as factory:
        result = await anonymize(factory, dry_run=True)

        user = await stored_user(factory)
        events = await anonymization_events(factory)

    assert result.tables["users"] == 1
    assert user == replace(ANA, created_at=user.created_at)
    assert events == []


class FailingEraser:
    async def erase(self, user_id: UUID, anonymized_name: str) -> ErasureReport:
        raise RuntimeError("disk full")


async def test_a_failing_eraser_undoes_everything() -> None:
    async with world() as factory:
        async with factory() as session:
            clock = FixedClock(NOW)
            users = SqlAlchemyUserRepository(session)
            zone = ZoneInfo(get_settings().work_time_zone)
            handler = AnonymizeEmployeeHandler(
                users,
                user_activity_readers(session, zone),
                SqlAlchemyMonthLock(session),
                [*personal_data_erasers(session, clock), FailingEraser()],
                SqlAlchemyUnitOfWork(session),
                AuditLoggerService(users, SqlAlchemyAuditLogRepository(session), clock),
                clock,
                zone,
                1825,
            )
            with pytest.raises(RuntimeError):
                await handler.handle(
                    AnonymizeEmployeeCommand(
                        employee_id=ANA.id,
                        actor_id=ADMIN.id,
                        reason=RETENTION,
                        source=AnonymizationSource.API,
                    )
                )

        user = await stored_user(factory)
        async with factory() as session:
            tokens = await session.scalar(select(func.count()).select_from(RefreshTokenModel))

    assert user.full_name == ANA.full_name
    assert user.anonymized_at is None
    assert tokens == 1
