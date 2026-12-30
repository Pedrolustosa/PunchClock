from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import punch_clock.main  # noqa: F401
from punch_clock.core.database import Base
from punch_clock.core.initializer import seed_roles
from punch_clock.modules.roles.domain.role import Role
from punch_clock.modules.roles.infrastructure.models import RoleModel
from punch_clock.modules.roles.infrastructure.role_repository import SqlAlchemyRoleRepository
from punch_clock.modules.users.domain.employee_status import EmployeeStatus
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.modules.users.infrastructure.team_access import SqlAlchemyTeamAccess
from punch_clock.modules.users.infrastructure.user_repository import SqlAlchemyUserRepository
from punch_clock.shared.team_access import NotInTeamError, TeamScope
from tests.fakes import (
    FakeTeamAccess,
    InMemoryRoleRepository,
    InMemoryUserRepository,
    actor_of,
    admin_actor,
    make_user,
)

MANAGER_A = make_user(
    email="gestora.a@punchclock.dev",
    full_name="Gestora A",
    roles=(UserRole.MANAGER, UserRole.EMPLOYEE),
)
MANAGER_B = make_user(
    email="gestor.b@punchclock.dev",
    full_name="Gestor B",
    roles=(UserRole.MANAGER, UserRole.EMPLOYEE),
)
ADMIN_MANAGER = make_user(
    email="admin@punchclock.dev",
    full_name="Admin Gestor",
    roles=(UserRole.ADMIN, UserRole.MANAGER),
)
ANA = replace(make_user(email="ana@punchclock.dev", full_name="Ana"), manager_id=MANAGER_A.id)
BRUNO = replace(
    make_user(email="bruno@punchclock.dev", full_name="Bruno", is_active=False),
    manager_id=MANAGER_A.id,
)
CARLA = replace(make_user(email="carla@punchclock.dev", full_name="Carla"), manager_id=MANAGER_B.id)
DAVI = make_user(email="davi@punchclock.dev", full_name="Davi")
NETA = replace(make_user(email="neta@punchclock.dev", full_name="Neta"), manager_id=ANA.id)
HELENA = make_user(email="helena@punchclock.dev", full_name="Helena RH", roles=(UserRole.HR,))
PEOPLE = [MANAGER_A, MANAGER_B, ADMIN_MANAGER, HELENA, ANA, BRUNO, CARLA, DAVI, NETA]


def with_department(user: User, department: str) -> User:
    return replace(user, department=department)


@asynccontextmanager
async def database(*users: User) -> AsyncIterator[AsyncSession]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        for role in UserRole:
            session.add(RoleModel(id=uuid4(), name=role.value))
        await session.flush()
        repository = SqlAlchemyUserRepository(session)
        for user in sorted(users, key=lambda item: item.manager_id is not None):
            await repository.add(user)
        await session.commit()
        yield session
    await engine.dispose()


def test_actor_reads_roles() -> None:
    assert actor_of(MANAGER_A).is_manager is True
    assert actor_of(MANAGER_A).is_admin is False
    assert actor_of(ADMIN_MANAGER).is_admin is True
    assert actor_of(DAVI).is_manager is False
    assert actor_of(HELENA).is_hr is True
    assert actor_of(HELENA).has_company_scope is True
    assert actor_of(HELENA).is_admin is False
    assert actor_of(MANAGER_A).has_company_scope is False


def test_scope_includes_everyone_or_only_its_ids() -> None:
    everyone = TeamScope(all_users=True)
    team = TeamScope(all_users=False, user_ids=frozenset({ANA.id}))

    assert everyone.includes(uuid4()) is True
    assert everyone.restriction() is None
    assert team.includes(ANA.id) is True
    assert team.includes(CARLA.id) is False
    assert team.restriction() == frozenset({ANA.id})
    assert TeamScope(all_users=False).restriction() == frozenset()


def test_not_in_team_message() -> None:
    assert NotInTeamError().message == "O funcionário não pertence à sua equipe"


@pytest.mark.parametrize("make_access", ["fake", "sql"])
async def test_scope_by_role(make_access: str) -> None:
    async with database(*PEOPLE) as session:
        access = (
            FakeTeamAccess(InMemoryUserRepository(PEOPLE))
            if make_access == "fake"
            else SqlAlchemyTeamAccess(session)
        )

        assert await access.scope(actor_of(ADMIN_MANAGER)) == TeamScope(all_users=True)
        assert await access.scope(actor_of(HELENA)) == TeamScope(all_users=True)
        assert await access.scope(actor_of(MANAGER_A)) == TeamScope(
            all_users=False, user_ids=frozenset({ANA.id, BRUNO.id})
        )
        assert await access.scope(actor_of(MANAGER_B)) == TeamScope(
            all_users=False, user_ids=frozenset({CARLA.id})
        )
        assert await access.scope(actor_of(DAVI)) == TeamScope(all_users=False)
        assert await access.scope(actor_of(ANA)) == TeamScope(all_users=False)


@pytest.mark.parametrize("make_access", ["fake", "sql"])
async def test_ensure_can_access(make_access: str) -> None:
    async with database(*PEOPLE) as session:
        access = (
            FakeTeamAccess(InMemoryUserRepository(PEOPLE))
            if make_access == "fake"
            else SqlAlchemyTeamAccess(session)
        )

        await access.ensure_can_access(actor_of(MANAGER_A), ANA.id)
        await access.ensure_can_access(actor_of(MANAGER_A), BRUNO.id)
        await access.ensure_can_access(admin_actor(), CARLA.id)
        await access.ensure_can_access(admin_actor(), uuid4())
        for actor, target in [
            (MANAGER_A, CARLA.id),
            (MANAGER_A, MANAGER_A.id),
            (MANAGER_A, NETA.id),
            (MANAGER_A, uuid4()),
            (DAVI, ANA.id),
        ]:
            with pytest.raises(NotInTeamError):
                await access.ensure_can_access(actor_of(actor), target)


async def test_sql_repository_manager_queries() -> None:
    async with database(*PEOPLE) as session:
        users = SqlAlchemyUserRepository(session)

        assert sorted(map(str, await users.list_direct_report_ids(MANAGER_A.id))) == sorted(
            [str(ANA.id), str(BRUNO.id)]
        )
        assert await users.count_active_reports(MANAGER_A.id) == 1
        assert await users.count_active_reports(DAVI.id) == 0
        assert await users.get_manager_chain(NETA.id, 20) == [ANA.id, MANAGER_A.id]
        assert await users.get_manager_chain(NETA.id, 1) == [ANA.id]
        assert await users.get_manager_chain(DAVI.id, 20) == []
        assert [user.full_name for user in await users.list_managers()] == [
            "Admin Gestor",
            "Gestor B",
            "Gestora A",
        ]
        stored = await users.get_by_id(ANA.id)
        assert stored is not None and stored.manager_id == MANAGER_A.id


async def test_sql_list_managers_skips_inactive_and_non_managers() -> None:
    inactive = replace(MANAGER_B, is_active=False)
    async with database(MANAGER_A, inactive, DAVI) as session:
        managers = await SqlAlchemyUserRepository(session).list_managers()

    assert [manager.id for manager in managers] == [MANAGER_A.id]


async def test_sql_search_and_reports_filter_by_team() -> None:
    people = [
        with_department(ANA, "TI"),
        with_department(BRUNO, "RH"),
        with_department(CARLA, "Financeiro"),
        MANAGER_A,
        MANAGER_B,
    ]
    async with database(*people) as session:
        users = SqlAlchemyUserRepository(session)
        team = {ANA.id, BRUNO.id}

        found, total = await users.search(None, EmployeeStatus.ALL, 1, 10, user_ids=team)
        by_manager, _ = await users.search(None, EmployeeStatus.ALL, 1, 10, manager_id=MANAGER_B.id)
        nobody, none_total = await users.search(None, EmployeeStatus.ALL, 1, 10, user_ids=set())
        report = await users.list_for_report(EmployeeStatus.ACTIVE, None, None, team)

        assert ([user.full_name for user in found], total) == (["Ana", "Bruno"], 2)
        assert [user.full_name for user in by_manager] == ["Carla"]
        assert (nobody, none_total) == ([], 0)
        assert [user.full_name for user in report] == ["Ana"]
        assert await users.list_departments(team) == ["RH", "TI"]
        assert await users.list_departments() == ["Financeiro", "RH", "TI"]


async def test_sql_update_changes_and_clears_manager() -> None:
    async with database(MANAGER_A, MANAGER_B, ANA) as session:
        users = SqlAlchemyUserRepository(session)

        await users.update(replace(ANA, manager_id=MANAGER_B.id))
        moved = await users.get_by_id(ANA.id)
        await users.update(replace(ANA, manager_id=None))
        cleared = await users.get_by_id(ANA.id)

    assert moved is not None and moved.manager_id == MANAGER_B.id
    assert cleared is not None and cleared.manager_id is None


async def test_seed_creates_missing_roles_in_existing_database() -> None:
    async with database() as session:
        await session.execute(RoleModel.__table__.delete().where(RoleModel.name == "Manager"))
        roles = SqlAlchemyRoleRepository(session)

        first = await seed_roles(roles)
        second = await seed_roles(roles)
        names = (await session.execute(select(RoleModel.name).order_by(RoleModel.name))).scalars()

        assert first == ["Manager"]
        assert second == []
        assert list(names) == ["Admin", "Employee", "HR", "Manager", "SeniorManager"]


async def test_seed_is_idempotent_in_memory() -> None:
    roles = InMemoryRoleRepository(["Admin", "Employee"])

    assert await seed_roles(roles) == ["HR", "SeniorManager", "Manager"]
    assert await seed_roles(roles) == []
    assert sorted(role.name for role in roles.roles) == [
        "Admin",
        "Employee",
        "HR",
        "Manager",
        "SeniorManager",
    ]
    assert isinstance(roles.roles[-1], Role)


PAULA = make_user(
    email="paula@punchclock.dev",
    full_name="Paula Gerente",
    roles=(UserRole.SENIOR_MANAGER, UserRole.EMPLOYEE),
)
LUCAS = replace(
    make_user(
        email="lucas@punchclock.dev",
        full_name="Lucas Gestor",
        roles=(UserRole.MANAGER, UserRole.EMPLOYEE),
    ),
    manager_id=PAULA.id,
)
DIRECT = replace(make_user(email="direta@punchclock.dev", full_name="Direta"), manager_id=PAULA.id)
TEAM = replace(make_user(email="time@punchclock.dev", full_name="Time"), manager_id=LUCAS.id)
DEEP = replace(make_user(email="funda@punchclock.dev", full_name="Funda"), manager_id=TEAM.id)
OUTSIDE = make_user(email="fora@punchclock.dev", full_name="Fora")
TREE = [PAULA, LUCAS, DIRECT, TEAM, DEEP, OUTSIDE]


def test_senior_manager_actor_leads_a_team() -> None:
    assert actor_of(PAULA).is_senior_manager is True
    assert actor_of(PAULA).is_manager is True
    assert actor_of(PAULA).has_company_scope is False
    assert actor_of(LUCAS).is_senior_manager is False
    assert PAULA.is_manager is True


@pytest.mark.parametrize("make_access", ["fake", "sql"])
async def test_senior_manager_sees_the_whole_tree_below(make_access: str) -> None:
    async with database(PAULA, LUCAS, DIRECT, OUTSIDE) as session:
        repository = SqlAlchemyUserRepository(session)
        await repository.add(TEAM)
        await repository.add(DEEP)
        await session.commit()
        access = (
            FakeTeamAccess(InMemoryUserRepository(TREE))
            if make_access == "fake"
            else SqlAlchemyTeamAccess(session)
        )

        assert await access.scope(actor_of(PAULA)) == TeamScope(
            all_users=False, user_ids=frozenset({LUCAS.id, DIRECT.id, TEAM.id, DEEP.id})
        )
        assert await access.scope(actor_of(LUCAS)) == TeamScope(
            all_users=False, user_ids=frozenset({TEAM.id})
        )
        await access.ensure_can_access(actor_of(PAULA), DEEP.id)
        with pytest.raises(NotInTeamError):
            await access.ensure_can_access(actor_of(PAULA), OUTSIDE.id)


async def test_senior_managers_are_listed_as_managers() -> None:
    async with database(*TREE) as session:
        managers = await SqlAlchemyUserRepository(session).list_managers()

    assert [user.full_name for user in managers] == ["Lucas Gestor", "Paula Gerente"]
