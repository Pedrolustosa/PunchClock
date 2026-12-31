from collections.abc import Collection
from typing import Protocol
from uuid import UUID

from punch_clock.modules.users.domain.employee_status import EmployeeStatus
from punch_clock.modules.users.domain.registration_status import RegistrationStatus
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
        manager_id: UUID | None = None,
        user_ids: Collection[UUID] | None = None,
        registration_status: RegistrationStatus = RegistrationStatus.APPROVED,
    ) -> tuple[list[User], int]: ...

    async def list_for_report(
        self,
        status: EmployeeStatus,
        department: str | None,
        search: str | None,
        user_ids: Collection[UUID] | None = None,
    ) -> list[User]: ...

    async def list_departments(self, user_ids: Collection[UUID] | None = None) -> list[str]: ...

    async def list_direct_report_ids(self, manager_id: UUID) -> list[UUID]: ...

    async def count_active_reports(self, manager_id: UUID) -> int: ...

    async def get_manager_chain(self, user_id: UUID, max_depth: int) -> list[UUID]: ...

    async def list_managers(self) -> list[User]: ...

    async def count_active_admins(self) -> int: ...

    async def get_company_approver_ids(self) -> list[UUID]: ...

    async def add(self, user: User) -> None: ...

    async def update(self, user: User) -> None: ...
