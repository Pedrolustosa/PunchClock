from collections.abc import AsyncIterator
from dataclasses import replace
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import punch_clock.main  # noqa: F401
from punch_clock.core.database import Base
from punch_clock.modules.reports.application.employee_filter import EmployeeFilter
from punch_clock.modules.reports.application.employee_loader import (
    MAX_REPORT_EMPLOYEES,
    load_report_employees,
)
from punch_clock.modules.roles.infrastructure.models import RoleModel
from punch_clock.modules.users.domain.employee_status import EmployeeStatus
from punch_clock.modules.users.domain.registration_status import RegistrationStatus
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.modules.users.infrastructure.team_access import SqlAlchemyTeamAccess
from punch_clock.modules.users.infrastructure.user_repository import SqlAlchemyUserRepository
from punch_clock.shared.team_access import Actor, TeamScope
from tests.fakes import make_user

MANAGER = make_user(email="gestor@empresa.com", full_name="Gil Gestor", roles=(UserRole.MANAGER,))
HR = make_user(email="rh@empresa.com", full_name="Rita RH", roles=(UserRole.HR,))


def employee(index: int, status: RegistrationStatus = RegistrationStatus.APPROVED) -> User:
    return make_user(
        email=f"pessoa{index}-{status.value.lower()}@empresa.com",
        full_name=f"Pessoa {index} {status.value}",
        is_active=status == RegistrationStatus.APPROVED,
        manager_id=MANAGER.id,
        registration_status=status,
    )


def with_department(user: User, department: str) -> User:
    return replace(user, department=department)


@pytest.fixture
async def session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with async_sessionmaker(engine, expire_on_commit=False)() as session:
        for role in UserRole:
            session.add(RoleModel(id=uuid4(), name=role.value))
        await session.flush()
        yield session
    await engine.dispose()


async def seed(session: AsyncSession, *users: User) -> SqlAlchemyUserRepository:
    repository = SqlAlchemyUserRepository(session)
    for user in users:
        await repository.add(user)
    await session.commit()
    return repository


APPROVED = with_department(employee(1), "Vendas")
PENDING = with_department(employee(2, RegistrationStatus.PENDING), "Fantasma")
REJECTED = with_department(employee(3, RegistrationStatus.REJECTED), "Recusado")
PENDING_HR = make_user(
    email="rh-pendente@empresa.com",
    roles=(UserRole.HR,),
    is_active=True,
    registration_status=RegistrationStatus.PENDING,
)
PENDING_MANAGER = make_user(
    email="gestor-pendente@empresa.com",
    roles=(UserRole.MANAGER,),
    is_active=True,
    registration_status=RegistrationStatus.PENDING,
)
EVERYONE = (MANAGER, HR, APPROVED, PENDING, REJECTED, PENDING_HR, PENDING_MANAGER)
HIDDEN = {PENDING.id, REJECTED.id, PENDING_HR.id, PENDING_MANAGER.id}


async def test_every_loader_ignores_unapproved_accounts(session: AsyncSession) -> None:
    users = await seed(session, *EVERYONE)
    visible = {MANAGER.id, HR.id, APPROVED.id}

    assert {user.id for user in await users.list_all()} == visible
    assert {user.id for user in await users.list_active()} == visible
    assert await users.list_departments() == ["Vendas"]
    assert set(await users.list_direct_report_ids(MANAGER.id)) == {APPROVED.id}
    assert set(await users.get_company_approver_ids()) == {HR.id}
    assert {user.id for user in await users.list_managers()} == {MANAGER.id}
    for status in EmployeeStatus:
        found = await users.list_for_report(status, None, None)
        assert not HIDDEN & {user.id for user in found}, status
    page, total = await users.search(None, EmployeeStatus.ALL, 1, 50)
    assert {user.id for user in page} == visible
    assert total == 3


async def test_search_can_ask_for_one_registration_status(session: AsyncSession) -> None:
    users = await seed(session, *EVERYONE)

    pending, total = await users.search(
        None, EmployeeStatus.ALL, 1, 50, registration_status=RegistrationStatus.PENDING
    )

    assert {user.id for user in pending} == {PENDING.id, PENDING_HR.id, PENDING_MANAGER.id}
    assert total == 3
    stored = await users.get_by_id(PENDING.id)
    assert stored is not None and stored.registration_status == RegistrationStatus.PENDING


async def test_team_scope_skips_unapproved_reports(session: AsyncSession) -> None:
    await seed(session, *EVERYONE)
    actor = Actor(user_id=MANAGER.id, roles=frozenset({UserRole.MANAGER.value}))

    scope = await SqlAlchemyTeamAccess(session).scope(actor)

    assert scope.user_ids == frozenset({APPROVED.id})


async def test_report_limit_counts_only_approved_accounts(session: AsyncSession) -> None:
    approved = [employee(index) for index in range(MAX_REPORT_EMPLOYEES)]
    pending = [employee(index, RegistrationStatus.PENDING) for index in range(MAX_REPORT_EMPLOYEES)]
    users = await seed(session, *approved, *pending)

    loaded = await load_report_employees(users, EmployeeFilter(), TeamScope(all_users=True))

    assert len(loaded) == MAX_REPORT_EMPLOYEES
    assert all(user.is_approved for user in loaded)


async def test_approval_makes_the_account_visible(session: AsyncSession) -> None:
    users = await seed(session, MANAGER, PENDING)

    await users.update(PENDING.approve_registration())
    await session.commit()

    assert {user.id for user in await users.list_all()} == {MANAGER.id, PENDING.id}
    assert set(await users.list_direct_report_ids(MANAGER.id)) == {PENDING.id}
