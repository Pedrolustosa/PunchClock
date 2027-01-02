from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Protocol
from uuid import UUID


class AuditAction(StrEnum):
    AUTH_REGISTERED = "Auth.Registered"
    AUTH_LOGIN_SUCCEEDED = "Auth.LoginSucceeded"
    AUTH_LOGIN_FAILED = "Auth.LoginFailed"
    AUTH_LOGGED_OUT = "Auth.LoggedOut"
    AUTH_REFRESH_REUSE_DETECTED = "Auth.RefreshReuseDetected"
    PROFILE_UPDATED = "Profile.Updated"
    PROFILE_PASSWORD_CHANGED = "Profile.PasswordChanged"
    EMPLOYEE_CREATED = "Employee.Created"
    EMPLOYEE_UPDATED = "Employee.Updated"
    EMPLOYEE_ACTIVATED = "Employee.Activated"
    EMPLOYEE_DEACTIVATED = "Employee.Deactivated"
    EMPLOYEE_REGISTRATION_APPROVED = "Employee.RegistrationApproved"
    EMPLOYEE_REGISTRATION_REJECTED = "Employee.RegistrationRejected"
    EMPLOYEE_ANONYMIZED = "Employee.Anonymized"
    ROLE_ASSIGNED = "Role.Assigned"
    ROLE_REMOVED = "Role.Removed"
    SCHEDULE_UPDATED = "Schedule.Updated"
    ADJUSTMENT_CREATED = "Adjustment.Created"
    ADJUSTMENT_CANCELLED = "Adjustment.Cancelled"
    ADJUSTMENT_APPROVED = "Adjustment.Approved"
    ADJUSTMENT_REJECTED = "Adjustment.Rejected"
    ABSENCE_CREATED = "Absence.Created"
    ABSENCE_REMOVED = "Absence.Removed"
    HOLIDAY_CREATED = "Holiday.Created"
    HOLIDAY_REMOVED = "Holiday.Removed"
    HOLIDAY_IMPORTED_NATIONAL = "Holiday.ImportedNational"
    HOUR_BANK_ENTRY_CREATED = "HourBankEntry.Created"
    MONTH_CLOSURE_CLOSED = "MonthClosure.Closed"
    MONTH_CLOSURE_REOPENED = "MonthClosure.Reopened"
    EXPORT_GENERATED = "Export.Generated"
    INCONSISTENCY_DISMISSED = "Inconsistency.Dismissed"
    INCONSISTENCY_RESTORED = "Inconsistency.Restored"
    INCONSISTENCY_EXPLAINED = "Inconsistency.Explained"
    WORK_SITE_CREATED = "WorkSite.Created"
    WORK_SITE_UPDATED = "WorkSite.Updated"
    WORK_SITE_DELETED = "WorkSite.Deleted"
    GEOLOCATION_MODE_CHANGED = "Geolocation.ModeChanged"
    GEOLOCATION_NOTICE_ACKNOWLEDGED = "Geolocation.NoticeAcknowledged"
    GEOLOCATION_PURGED = "Geolocation.Purged"
    MAINTENANCE_PURGED = "Maintenance.Purged"

    @property
    def entity_type(self) -> str:
        return self.value.split(".", 1)[0]


@dataclass(frozen=True, slots=True)
class AuditEvent:
    action: AuditAction
    entity_type: str
    entity_id: str | None
    actor_id: UUID | None
    subject_user_id: UUID | None
    details: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def of(
        cls,
        action: AuditAction,
        entity_id: object | None,
        actor_id: UUID | None,
        subject_user_id: UUID | None,
        details: dict[str, Any] | None = None,
    ) -> "AuditEvent":
        return cls(
            action=action,
            entity_type=action.entity_type,
            entity_id=None if entity_id is None else str(entity_id),
            actor_id=actor_id,
            subject_user_id=subject_user_id,
            details=details or {},
        )


def free_text_summary(text: str | None) -> dict[str, Any]:
    return {"hasNote": bool(text), "noteLength": len(text) if text else 0}


class AuditLogger(Protocol):
    async def record(self, event: AuditEvent) -> None: ...
