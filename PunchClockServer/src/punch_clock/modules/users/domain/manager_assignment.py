from collections.abc import Sequence
from uuid import UUID

from punch_clock.modules.users.domain.exceptions import (
    InvalidManagerError,
    ManagerCycleError,
    SelfManagerError,
)
from punch_clock.modules.users.domain.user import User

MAX_MANAGER_CHAIN_DEPTH = 20


def validate_manager_assignment(
    employee_id: UUID | None, manager: User | None, chain: Sequence[UUID]
) -> None:
    if manager is None:
        raise InvalidManagerError()
    if employee_id is not None and manager.id == employee_id:
        raise SelfManagerError()
    if not manager.is_active or not manager.is_manager:
        raise InvalidManagerError()
    if employee_id is None:
        return
    if employee_id in chain or len(chain) >= MAX_MANAGER_CHAIN_DEPTH:
        raise ManagerCycleError()
