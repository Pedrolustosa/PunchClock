from dataclasses import replace
from datetime import UTC, datetime, time
from uuid import uuid4

import pytest

from punch_clock.modules.auth.application.commands.register_command import RegisterCommand
from punch_clock.modules.auth.application.handlers.register_handler import RegisterHandler
from punch_clock.modules.schedules.application.commands.upsert_schedule_command import (
    UpsertScheduleCommand,
)
from punch_clock.modules.schedules.application.handlers.upsert_schedule_handler import (
    UpsertScheduleHandler,
)
from punch_clock.modules.schedules.domain.weekday import Weekday
from punch_clock.modules.schedules.domain.work_schedule import WorkSchedule
from punch_clock.modules.users.application.commands.assign_role_command import AssignRoleCommand
from punch_clock.modules.users.application.commands.create_employee_command import (
    CreateEmployeeCommand,
)
from punch_clock.modules.users.application.commands.remove_role_command import RemoveRoleCommand
from punch_clock.modules.users.application.commands.set_employee_active_command import (
    SetEmployeeActiveCommand,
)
from punch_clock.modules.users.application.commands.update_employee_command import (
    UpdateEmployeeCommand,
)
from punch_clock.modules.users.application.handlers.assign_role_handler import AssignRoleHandler
from punch_clock.modules.users.application.handlers.create_employee_handler import (
    CreateEmployeeHandler,
)
from punch_clock.modules.users.application.handlers.remove_role_handler import RemoveRoleHandler
from punch_clock.modules.users.application.handlers.set_employee_active_handler import (
    SetEmployeeActiveHandler,
)
from punch_clock.modules.users.application.handlers.update_employee_handler import (
    UpdateEmployeeHandler,
)
from punch_clock.modules.users.domain.exceptions import (
    CannotDeactivateSelfError,
    EmailAlreadyRegisteredError,
    UserNotFoundError,
)
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.shared.audit import AuditAction
from tests.fakes import (
    FakeAuditLogger,
    FakeNotificationPublisher,
    FakePasswordHasher,
    FakeSessionRevoker,
    FakeUnitOfWork,
    FixedClock,
    InMemoryRoleRepository,
    InMemoryScheduleRepository,
    InMemoryUserRepository,
    make_user,
    open_limiter,
)
from tests.modules.audit.helpers import only_event, walk

NOW = datetime(2026, 12, 24, 15, 0, tzinfo=UTC)
PASSWORD = "S3nh@Secreta!"
ADMIN = make_user(email="admin@punchclock.dev", full_name="Alice Admin", roles=(UserRole.ADMIN,))


def employee(**changes: object) -> User:
    base = make_user(email="ana@punchclock.dev", full_name="Ana Souza", password=PASSWORD)
    return replace(
        base, registration_number="A-1", job_title="Analista", department="TI", **changes
    )


class Users:
    def __init__(self, *people: User) -> None:
        self.users = InMemoryUserRepository([ADMIN, *people])
        self.unit_of_work = FakeUnitOfWork()
        self.audit = FakeAuditLogger()

    def create(self) -> CreateEmployeeHandler:
        return CreateEmployeeHandler(
            self.users,
            InMemoryRoleRepository(),
            FakePasswordHasher(),
            FixedClock(NOW),
            self.unit_of_work,
            self.audit,
        )

    def update(self) -> UpdateEmployeeHandler:
        return UpdateEmployeeHandler(
            self.users, InMemoryRoleRepository(), self.unit_of_work, self.audit
        )

    def set_active(self) -> SetEmployeeActiveHandler:
        return SetEmployeeActiveHandler(
            self.users, FakeSessionRevoker(), self.unit_of_work, self.audit
        )


def update_command(target: User, **changes: object) -> UpdateEmployeeCommand:
    values: dict[str, object] = {
        "employee_id": target.id,
        "actor_id": ADMIN.id,
        "full_name": target.full_name,
        "email": target.email,
        "roles": target.roles,
        "registration_number": target.registration_number,
        "job_title": target.job_title,
        "department": target.department,
        **changes,
    }
    return UpdateEmployeeCommand(**{"actor_roles": frozenset({"Admin"}), **values})


async def test_register_records_the_user_as_actor_and_subject() -> None:
    users = InMemoryUserRepository()
    audit = FakeAuditLogger()
    handler = RegisterHandler(
        users,
        InMemoryRoleRepository(),
        FakePasswordHasher(),
        FakeUnitOfWork(),
        audit,
        open_limiter(),
        enabled=True,
    )

    result = await handler.handle(
        RegisterCommand(
            full_name="Jane Roe",
            email="jane@punchclock.dev",
            phone_number=None,
            password=PASSWORD,
        )
    )

    event = only_event(audit, AuditAction.AUTH_REGISTERED)
    assert event.entity_id == str(result.id)
    assert event.actor_id == event.subject_user_id == result.id
    assert event.details == {
        "email": "jane@punchclock.dev",
        "roles": ["Employee"],
        "registrationStatus": "Pending",
    }
    assert not any(PASSWORD in text for text in walk(event.details))


async def test_register_with_taken_email_records_nothing() -> None:
    audit = FakeAuditLogger()
    handler = RegisterHandler(
        InMemoryUserRepository([employee()]),
        InMemoryRoleRepository(),
        FakePasswordHasher(),
        FakeUnitOfWork(),
        audit,
        open_limiter(),
        enabled=True,
    )

    with pytest.raises(EmailAlreadyRegisteredError):
        await handler.handle(
            RegisterCommand(
                full_name="Ana",
                email="ana@punchclock.dev",
                phone_number=None,
                password=PASSWORD,
            )
        )

    assert audit.events == []


async def test_create_employee_records_details_without_password() -> None:
    scenario = Users()

    result = await scenario.create().handle(
        CreateEmployeeCommand(
            actor_roles=frozenset({"Admin"}),
            full_name="Bruno Lima",
            email="bruno@punchclock.dev",
            password=PASSWORD,
            roles=(UserRole.EMPLOYEE, UserRole.ADMIN),
            registration_number="B-2",
            job_title="Dev",
            department="TI",
            actor_id=ADMIN.id,
        )
    )

    event = only_event(scenario.audit, AuditAction.EMPLOYEE_CREATED)
    assert (event.entity_id, event.actor_id, event.subject_user_id) == (
        str(result.id),
        ADMIN.id,
        result.id,
    )
    assert event.details == {
        "email": "bruno@punchclock.dev",
        "roles": ["Admin", "Employee"],
        "registrationNumber": "B-2",
        "jobTitle": "Dev",
        "department": "TI",
    }
    texts = list(walk(event.details))
    assert not any(PASSWORD in text or "hashed:" in text for text in texts)
    assert not any("password" in text.lower() for text in texts)


async def test_create_employee_with_taken_email_records_nothing() -> None:
    scenario = Users(employee())

    with pytest.raises(EmailAlreadyRegisteredError):
        await scenario.create().handle(
            CreateEmployeeCommand(
                actor_roles=frozenset({"Admin"}),
                full_name="Ana",
                email="ana@punchclock.dev",
                password=PASSWORD,
                roles=(UserRole.EMPLOYEE,),
                registration_number=None,
                job_title=None,
                department=None,
                actor_id=ADMIN.id,
            )
        )

    assert scenario.audit.events == []


async def test_update_records_only_changed_fields() -> None:
    target = employee()
    scenario = Users(target)

    await scenario.update().handle(
        update_command(target, job_title="Coordenadora", roles=(UserRole.ADMIN, UserRole.EMPLOYEE))
    )

    event = only_event(scenario.audit, AuditAction.EMPLOYEE_UPDATED)
    assert (event.entity_id, event.actor_id, event.subject_user_id) == (
        str(target.id),
        ADMIN.id,
        target.id,
    )
    assert event.details == {
        "changes": {
            "jobTitle": ["Analista", "Coordenadora"],
            "roles": [["Employee"], ["Admin", "Employee"]],
        }
    }


async def test_update_records_name_email_registration_and_department() -> None:
    target = employee()
    scenario = Users(target)

    await scenario.update().handle(
        update_command(
            target,
            full_name="Ana Lima",
            email="ANA.LIMA@punchclock.dev",
            registration_number="A-9",
            department=None,
        )
    )

    changes = only_event(scenario.audit, AuditAction.EMPLOYEE_UPDATED).details["changes"]
    assert changes == {
        "fullName": ["Ana Souza", "Ana Lima"],
        "email": ["ana@punchclock.dev", "ana.lima@punchclock.dev"],
        "registrationNumber": ["A-1", "A-9"],
        "department": ["TI", None],
    }
    assert not any(PASSWORD in text or "hashed:" in text for text in walk(changes))


async def test_update_without_changes_records_nothing() -> None:
    target = employee()
    scenario = Users(target)

    await scenario.update().handle(update_command(target))

    assert scenario.audit.events == []


async def test_update_of_unknown_employee_records_nothing() -> None:
    scenario = Users()

    with pytest.raises(UserNotFoundError):
        await scenario.update().handle(update_command(employee(), job_title="X"))

    assert scenario.audit.events == []


@pytest.mark.parametrize(
    ("is_active", "action"),
    [(False, AuditAction.EMPLOYEE_DEACTIVATED), (True, AuditAction.EMPLOYEE_ACTIVATED)],
)
async def test_set_active_records_the_transition(is_active: bool, action: AuditAction) -> None:
    target = employee(is_active=not is_active)
    scenario = Users(target)

    await scenario.set_active().handle(
        SetEmployeeActiveCommand(employee_id=target.id, actor_id=ADMIN.id, is_active=is_active)
    )

    event = only_event(scenario.audit, action)
    assert (event.entity_id, event.actor_id, event.subject_user_id, event.details) == (
        str(target.id),
        ADMIN.id,
        target.id,
        {},
    )


async def test_set_active_without_change_or_refused_records_nothing() -> None:
    target = employee()
    scenario = Users(target)

    await scenario.set_active().handle(
        SetEmployeeActiveCommand(employee_id=target.id, actor_id=ADMIN.id, is_active=True)
    )
    with pytest.raises(CannotDeactivateSelfError):
        await scenario.set_active().handle(
            SetEmployeeActiveCommand(employee_id=ADMIN.id, actor_id=ADMIN.id, is_active=False)
        )

    assert scenario.audit.events == []


async def test_assign_and_remove_role_record_the_role() -> None:
    target = employee()
    scenario = Users(target)
    assign = AssignRoleHandler(
        scenario.users, InMemoryRoleRepository(), scenario.unit_of_work, scenario.audit
    )

    await assign.handle(
        AssignRoleCommand(user_id=target.id, role=UserRole.ADMIN, actor_id=ADMIN.id)
    )

    event = only_event(scenario.audit, AuditAction.ROLE_ASSIGNED)
    assert (event.entity_id, event.actor_id, event.subject_user_id, event.details) == (
        str(target.id),
        ADMIN.id,
        target.id,
        {"role": "Admin"},
    )

    scenario.audit.events.clear()
    remove = RemoveRoleHandler(scenario.users, scenario.unit_of_work, scenario.audit)
    await remove.handle(
        RemoveRoleCommand(user_id=target.id, role=UserRole.ADMIN, actor_id=ADMIN.id)
    )

    event = only_event(scenario.audit, AuditAction.ROLE_REMOVED)
    assert (event.actor_id, event.subject_user_id, event.details) == (
        ADMIN.id,
        target.id,
        {"role": "Admin"},
    )


async def test_role_operations_without_effect_or_unknown_user_record_nothing() -> None:
    target = employee()
    scenario = Users(target)
    assign = AssignRoleHandler(
        scenario.users, InMemoryRoleRepository(), scenario.unit_of_work, scenario.audit
    )
    remove = RemoveRoleHandler(scenario.users, scenario.unit_of_work, scenario.audit)

    await assign.handle(
        AssignRoleCommand(user_id=target.id, role=UserRole.EMPLOYEE, actor_id=ADMIN.id)
    )
    await remove.handle(
        RemoveRoleCommand(user_id=target.id, role=UserRole.ADMIN, actor_id=ADMIN.id)
    )
    with pytest.raises(UserNotFoundError):
        await assign.handle(
            AssignRoleCommand(user_id=uuid4(), role=UserRole.ADMIN, actor_id=ADMIN.id)
        )

    assert scenario.audit.events == []


def schedule_command(user_id, start: time) -> UpsertScheduleCommand:
    return UpsertScheduleCommand(
        user_id=user_id,
        start_time=start,
        end_time=time(17, 0),
        lunch_minutes=60,
        tolerance_minutes=10,
        work_days=(Weekday.FRIDAY, Weekday.MONDAY),
        actor_id=ADMIN.id,
    )


async def test_schedule_update_records_before_and_after() -> None:
    target = employee()
    schedules = InMemoryScheduleRepository()
    audit = FakeAuditLogger()
    handler = UpsertScheduleHandler(
        InMemoryUserRepository([ADMIN, target]),
        schedules,
        FixedClock(NOW),
        FakeUnitOfWork(),
        audit,
        FakeNotificationPublisher(),
    )

    await handler.handle(schedule_command(target.id, time(8, 0)))
    first = only_event(audit, AuditAction.SCHEDULE_UPDATED)
    audit.events.clear()
    await handler.handle(schedule_command(target.id, time(9, 0)))
    second = only_event(audit, AuditAction.SCHEDULE_UPDATED)

    after = {
        "startTime": time(8, 0),
        "endTime": time(17, 0),
        "lunchMinutes": 60,
        "toleranceMinutes": 10,
        "workDays": ["Monday", "Friday"],
    }
    assert (first.entity_id, first.actor_id, first.subject_user_id) == (
        str(target.id),
        ADMIN.id,
        target.id,
    )
    assert first.details == {"effectiveFrom": "2026-12-24", "before": None, "after": after}
    assert second.details == {
        "effectiveFrom": "2026-12-24",
        "before": after,
        "after": {**after, "startTime": time(9, 0)},
    }


async def test_schedule_update_with_existing_schedule_uses_it_as_before() -> None:
    target = employee()
    saved = WorkSchedule(
        user_id=target.id,
        start_time=time(7, 0),
        end_time=time(16, 0),
        lunch_minutes=30,
        tolerance_minutes=5,
        work_days=frozenset({Weekday.SATURDAY}),
        updated_at=NOW,
    )
    audit = FakeAuditLogger()
    handler = UpsertScheduleHandler(
        InMemoryUserRepository([ADMIN, target]),
        InMemoryScheduleRepository([saved]),
        FixedClock(NOW),
        FakeUnitOfWork(),
        audit,
        FakeNotificationPublisher(),
    )

    await handler.handle(schedule_command(target.id, time(8, 0)))

    assert only_event(audit, AuditAction.SCHEDULE_UPDATED).details["before"] == {
        "startTime": time(7, 0),
        "endTime": time(16, 0),
        "lunchMinutes": 30,
        "toleranceMinutes": 5,
        "workDays": ["Saturday"],
    }


async def test_schedule_for_unknown_user_records_nothing() -> None:
    audit = FakeAuditLogger()
    handler = UpsertScheduleHandler(
        InMemoryUserRepository([ADMIN]),
        InMemoryScheduleRepository(),
        FixedClock(NOW),
        FakeUnitOfWork(),
        audit,
        FakeNotificationPublisher(),
    )

    with pytest.raises(UserNotFoundError):
        await handler.handle(schedule_command(uuid4(), time(8, 0)))

    assert audit.events == []
