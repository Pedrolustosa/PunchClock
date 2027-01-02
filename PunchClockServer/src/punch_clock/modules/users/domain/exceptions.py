from typing import ClassVar

from punch_clock.shared.exceptions import (
    BusinessRuleError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)


class UserNotFoundError(NotFoundError):
    code: ClassVar[str] = "user.not_found"

    def __init__(self) -> None:
        super().__init__("User not found.")


class EmailAlreadyRegisteredError(ConflictError):
    code: ClassVar[str] = "user.email_taken"

    def __init__(self) -> None:
        super().__init__("Email is already registered.", field="email")


class RegistrationNumberAlreadyExistsError(ConflictError):
    code: ClassVar[str] = "user.registration_number_taken"

    def __init__(self) -> None:
        super().__init__("Registration number is already in use.", field="registrationNumber")


class LastActiveAdminError(BusinessRuleError):
    code: ClassVar[str] = "user.last_active_admin"

    def __init__(self) -> None:
        super().__init__("The system must keep at least one active administrator.")


class CannotDeactivateSelfError(BusinessRuleError):
    code: ClassVar[str] = "user.cannot_deactivate_self"

    def __init__(self) -> None:
        super().__init__("You cannot deactivate your own account.")


class CannotRemoveOwnAdminRoleError(BusinessRuleError):
    code: ClassVar[str] = "user.cannot_remove_own_admin"

    def __init__(self) -> None:
        super().__init__("You cannot remove your own administrator role.")


class CurrentPasswordRequiredError(BusinessRuleError):
    code: ClassVar[str] = "user.current_password_required"

    def __init__(self) -> None:
        super().__init__("Current password is required to change the password.")


class InvalidCurrentPasswordError(BusinessRuleError):
    code: ClassVar[str] = "user.invalid_current_password"

    def __init__(self) -> None:
        super().__init__("Current password is incorrect.")


class InvalidManagerError(BusinessRuleError):
    code: ClassVar[str] = "user.invalid_manager"

    def __init__(self) -> None:
        super().__init__(
            "The manager must be an active user with the Manager role.", field="managerId"
        )


class SelfManagerError(BusinessRuleError):
    code: ClassVar[str] = "user.self_manager"

    def __init__(self) -> None:
        super().__init__("An employee cannot be their own manager.", field="managerId")


class ManagerCycleError(BusinessRuleError):
    code: ClassVar[str] = "user.manager_cycle"

    def __init__(self) -> None:
        super().__init__(
            "This manager assignment would create a cycle in the reporting chain.",
            field="managerId",
        )


class ManagerHasReportsError(BusinessRuleError):
    code: ClassVar[str] = "user.manager_has_reports"

    def __init__(self) -> None:
        super().__init__(
            "This user still manages active employees. Reassign them to another manager first."
        )


class AdminRoleChangeForbiddenError(ForbiddenError):
    code: ClassVar[str] = "user.admin_role_change_forbidden"

    def __init__(self) -> None:
        super().__init__(
            "Only administrators can grant, remove or change the Admin role.", field="roles"
        )


class AdminTargetProtectedError(ForbiddenError):
    code: ClassVar[str] = "user.admin_target_protected"

    def __init__(self) -> None:
        super().__init__("Only an administrator can change another administrator.")


class RegistrationNotPendingError(ConflictError):
    code: ClassVar[str] = "user.registration_not_pending"

    def __init__(self) -> None:
        super().__init__("Only pending registrations can be approved or rejected.")


class RegistrationNotApprovedError(ConflictError):
    code: ClassVar[str] = "user.registration_not_approved"

    def __init__(self) -> None:
        super().__init__("This registration has not been approved. Approve or reject it instead.")
