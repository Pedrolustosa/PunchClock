import pytest

from punch_clock.modules.users.application.handlers.list_employees_handler import (
    ListEmployeesHandler,
)
from punch_clock.modules.users.application.queries.list_employees_query import (
    ListEmployeesQuery,
)
from punch_clock.modules.users.domain.employee_status import EmployeeStatus
from punch_clock.modules.users.infrastructure.user_repository import escape_like
from tests.fakes import FakeTeamAccess, InMemoryUserRepository, admin_actor, make_user

PEOPLE = [
    make_user(email="ana@punchclock.dev", full_name="Ana Souza", registration_number="EMP-001"),
    make_user(email="bruno@acme.dev", full_name="Bruno Alves", registration_number="EMP-002"),
    make_user(email="carla@punchclock.dev", full_name="carla Mendes", is_active=False),
    make_user(email="daniel@acme.dev", full_name="Daniel 100% Lima", registration_number="X-9"),
]


def with_team(users: InMemoryUserRepository) -> tuple[InMemoryUserRepository, FakeTeamAccess]:
    return users, FakeTeamAccess(users)


def query(
    search: str | None = None,
    status: EmployeeStatus = EmployeeStatus.ALL,
    page: int = 1,
    page_size: int = 10,
) -> ListEmployeesQuery:
    return ListEmployeesQuery(
        search=search, status=status, page=page, page_size=page_size, actor=admin_actor()
    )


async def names(search: str | None = None, status: EmployeeStatus = EmployeeStatus.ALL) -> list:
    handler = ListEmployeesHandler(*with_team(InMemoryUserRepository(PEOPLE)))
    result = await handler.handle(query(search=search, status=status))
    return [item.full_name for item in result.items]


async def test_lists_everyone_sorted_by_name() -> None:
    assert await names() == ["Ana Souza", "Bruno Alves", "carla Mendes", "Daniel 100% Lima"]


@pytest.mark.parametrize(
    ("search", "expected"),
    [
        ("souza", ["Ana Souza"]),
        ("ACME", ["Bruno Alves", "Daniel 100% Lima"]),
        ("emp-002", ["Bruno Alves"]),
        ("100%", ["Daniel 100% Lima"]),
        ("%", ["Daniel 100% Lima"]),
        ("nobody", []),
    ],
)
async def test_search_by_name_email_and_registration_number(search: str, expected: list) -> None:
    assert await names(search=search) == expected


async def test_filters_by_status() -> None:
    assert await names(status=EmployeeStatus.INACTIVE) == ["carla Mendes"]
    assert "carla Mendes" not in await names(status=EmployeeStatus.ACTIVE)
    assert len(await names(status=EmployeeStatus.ACTIVE)) == 3


async def test_paginates_with_totals() -> None:
    people = [
        make_user(email=f"user{i:02}@punchclock.dev", full_name=f"User {i:02}") for i in range(25)
    ]
    handler = ListEmployeesHandler(*with_team(InMemoryUserRepository(people)))

    first = await handler.handle(query(page=1, page_size=10))
    last = await handler.handle(query(page=3, page_size=10))
    beyond = await handler.handle(query(page=4, page_size=10))

    assert first.total_items == 25
    assert first.total_pages == 3
    assert [item.full_name for item in first.items][:2] == ["User 00", "User 01"]
    assert len(first.items) == 10
    assert len(last.items) == 5
    assert last.items[-1].full_name == "User 24"
    assert beyond.items == []
    assert beyond.total_pages == 3


async def test_empty_result_has_zero_pages() -> None:
    handler = ListEmployeesHandler(*with_team(InMemoryUserRepository()))

    result = await handler.handle(query())

    assert result.total_items == 0
    assert result.total_pages == 0
    assert result.items == []


def test_like_wildcards_are_escaped() -> None:
    assert escape_like("100%_off\\") == "100\\%\\_off\\\\"
