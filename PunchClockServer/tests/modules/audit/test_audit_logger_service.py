from dataclasses import replace
from datetime import UTC, date, datetime

from punch_clock.modules.audit.application.services.audit_logger_service import (
    AuditLoggerService,
)
from punch_clock.shared.audit import AuditAction, AuditEvent
from tests.fakes import (
    FakeUnitOfWork,
    FixedClock,
    InMemoryAuditLogRepository,
    InMemoryUserRepository,
    make_user,
)

NOW = datetime(2026, 12, 24, 15, 0, tzinfo=UTC)
ADMIN = make_user(email="admin@punchclock.dev", full_name="Alice Admin")
ANA = make_user(email="ana@punchclock.dev", full_name="Ana Souza")


def build() -> tuple[AuditLoggerService, InMemoryUserRepository, InMemoryAuditLogRepository]:
    users = InMemoryUserRepository([ADMIN, ANA])
    logs = InMemoryAuditLogRepository()
    return AuditLoggerService(users, logs, FixedClock(NOW)), users, logs


async def test_records_actor_subject_and_clock_time() -> None:
    service, _, logs = build()

    await service.record(
        AuditEvent.of(
            AuditAction.ABSENCE_CREATED,
            ANA.id,
            ADMIN.id,
            ANA.id,
            {"startDate": date(2026, 12, 1), "userId": ANA.id},
        )
    )

    [log] = logs.logs
    assert log.occurred_at == NOW
    assert (log.actor_id, log.actor_name, log.actor_email) == (
        ADMIN.id,
        "Alice Admin",
        "admin@punchclock.dev",
    )
    assert (log.subject_user_id, log.subject_name) == (ANA.id, "Ana Souza")
    assert (log.action, log.entity_type, log.entity_id) == (
        "Absence.Created",
        "Absence",
        str(ANA.id),
    )
    assert log.details == {"startDate": "2026-12-01", "userId": str(ANA.id)}


async def test_names_are_a_snapshot_of_the_moment() -> None:
    service, users, logs = build()
    await service.record(AuditEvent.of(AuditAction.EMPLOYEE_ACTIVATED, ANA.id, ADMIN.id, ANA.id))

    users.users[ANA.id] = replace(ANA, full_name="Ana Lima")
    users.users[ADMIN.id] = replace(ADMIN, full_name="Alice Nova", email="nova@punchclock.dev")

    assert (logs.logs[0].actor_name, logs.logs[0].actor_email) == (
        "Alice Admin",
        "admin@punchclock.dev",
    )
    assert logs.logs[0].subject_name == "Ana Souza"


async def test_without_actor_records_system() -> None:
    service, _, logs = build()

    await service.record(AuditEvent.of(AuditAction.HOLIDAY_IMPORTED_NATIONAL, None, None, None))

    [log] = logs.logs
    assert (log.actor_id, log.actor_name, log.actor_email) == (None, "System", None)
    assert (log.subject_user_id, log.subject_name) == (None, None)
    assert log.details == {}


async def test_does_not_commit() -> None:
    service, _, logs = build()
    unit_of_work = FakeUnitOfWork(logs)

    await service.record(AuditEvent.of(AuditAction.EMPLOYEE_ACTIVATED, ANA.id, ADMIN.id, ANA.id))
    await unit_of_work.rollback()

    assert unit_of_work.commits == 0
    assert logs.logs == []
