from dataclasses import replace
from uuid import uuid4

import pytest

from punch_clock.modules.users.domain.exceptions import (
    InvalidManagerError,
    ManagerCycleError,
    SelfManagerError,
)
from punch_clock.modules.users.domain.manager_assignment import (
    MAX_MANAGER_CHAIN_DEPTH,
    validate_manager_assignment,
)
from punch_clock.modules.users.domain.user_role import UserRole
from tests.fakes import make_user

MANAGER = make_user(full_name="Gestora", roles=(UserRole.MANAGER, UserRole.EMPLOYEE))


def test_active_manager_without_cycle_is_accepted() -> None:
    validate_manager_assignment(uuid4(), MANAGER, [])
    validate_manager_assignment(None, MANAGER, [])
    validate_manager_assignment(uuid4(), MANAGER, [uuid4()] * (MAX_MANAGER_CHAIN_DEPTH - 1))


def test_admin_with_manager_role_is_accepted() -> None:
    validate_manager_assignment(
        uuid4(), replace(MANAGER, roles=(UserRole.ADMIN, UserRole.MANAGER)), []
    )


@pytest.mark.parametrize(
    "manager",
    [
        None,
        replace(MANAGER, is_active=False),
        replace(MANAGER, roles=(UserRole.EMPLOYEE,)),
        replace(MANAGER, roles=(UserRole.ADMIN,)),
    ],
)
def test_missing_inactive_or_non_manager_is_invalid(manager) -> None:
    with pytest.raises(InvalidManagerError) as error:
        validate_manager_assignment(uuid4(), manager, [])

    assert error.value.field == "managerId"


def test_employee_cannot_manage_itself() -> None:
    with pytest.raises(SelfManagerError):
        validate_manager_assignment(MANAGER.id, MANAGER, [])


def test_employee_already_above_the_manager_is_a_cycle() -> None:
    employee_id = uuid4()

    with pytest.raises(ManagerCycleError):
        validate_manager_assignment(employee_id, MANAGER, [uuid4(), employee_id])


def test_chain_at_the_depth_limit_is_treated_as_cycle() -> None:
    with pytest.raises(ManagerCycleError):
        validate_manager_assignment(uuid4(), MANAGER, [uuid4()] * MAX_MANAGER_CHAIN_DEPTH)
