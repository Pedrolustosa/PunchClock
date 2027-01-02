from dataclasses import dataclass, replace
from datetime import datetime
from typing import Self
from uuid import UUID

from punch_clock.modules.users.domain.registration_status import RegistrationStatus
from punch_clock.modules.users.domain.user_role import LEADER_ROLES, UserRole


@dataclass(frozen=True, slots=True)
class User:
    id: UUID
    full_name: str
    email: str
    phone_number: str | None
    password_hash: str
    roles: tuple[UserRole, ...]
    created_at: datetime
    is_active: bool = True
    registration_number: str | None = None
    job_title: str | None = None
    department: str | None = None
    manager_id: UUID | None = None
    registration_status: RegistrationStatus = RegistrationStatus.APPROVED
    session_version: int = 0
    anonymized_at: datetime | None = None

    @property
    def is_anonymized(self) -> bool:
        return self.anonymized_at is not None

    @property
    def is_admin(self) -> bool:
        return UserRole.ADMIN in self.roles

    @property
    def is_manager(self) -> bool:
        return any(role in LEADER_ROLES for role in self.roles)

    @property
    def is_approved(self) -> bool:
        return self.registration_status == RegistrationStatus.APPROVED

    @property
    def is_pending(self) -> bool:
        return self.registration_status == RegistrationStatus.PENDING

    def approve_registration(self) -> Self:
        return replace(self, registration_status=RegistrationStatus.APPROVED, is_active=True)

    def reject_registration(self) -> Self:
        return replace(self, registration_status=RegistrationStatus.REJECTED, is_active=False)

    def activate(self) -> Self:
        return replace(self, is_active=True)

    def deactivate(self) -> Self:
        return replace(self, is_active=False)

    def update_profile(
        self,
        full_name: str,
        email: str,
        roles: tuple[UserRole, ...],
        registration_number: str | None,
        job_title: str | None,
        department: str | None,
        manager_id: UUID | None = None,
    ) -> Self:
        return replace(
            self,
            full_name=full_name,
            email=email,
            roles=roles,
            registration_number=registration_number,
            job_title=job_title,
            department=department,
            manager_id=manager_id,
        )
