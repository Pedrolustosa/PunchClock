from collections.abc import Collection
from typing import Protocol
from uuid import UUID

from punch_clock.modules.users.domain.employee_status import EmployeeStatus
from punch_clock.modules.users.domain.user import User


class UserRepository(Protocol):
    async def get_by_id(self, user_id: UUID) -> User | None: ...

    async def list_by_ids(self, user_ids: Collection[UUID]) -> list[User]: ...

    async def get_by_email(self, email: str) -> User | None: ...

    async def get_by_registration_number(self, registration_number: str) -> User | None: ...

    async def list_all(self) -> list[User]: ...

    async def list_active(self) -> list[User]: ...

    async def search(
        self,
        search: str | None,
        status: EmployeeStatus,
        page: int,
        page_size: int,
    ) -> tuple[list[User], int]: ...

    async def list_for_report(
        self,
        status: EmployeeStatus,
        department: str | None,
        search: str | None,
    ) -> list[User]: ...

    async def list_departments(self) -> list[str]: ...

    async def count_active_admins(self) -> int: ...

    async def add(self, user: User) -> None: ...

    async def update(self, user: User) -> None: ...
