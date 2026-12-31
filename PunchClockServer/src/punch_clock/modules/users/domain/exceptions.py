from punch_clock.shared.exceptions import (
    BusinessRuleError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)


class UserNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("User not found.")


class EmailAlreadyRegisteredError(ConflictError):
    def __init__(self) -> None:
        super().__init__("Email is already registered.", field="email")


class RegistrationNumberAlreadyExistsError(ConflictError):
    def __init__(self) -> None:
        super().__init__("Registration number is already in use.", field="registrationNumber")


class LastActiveAdminError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__("The system must keep at least one active administrator.")


class CannotDeactivateSelfError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__("You cannot deactivate your own account.")


class CannotRemoveOwnAdminRoleError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__("You cannot remove your own administrator role.")


class CurrentPasswordRequiredError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__("Current password is required to change the password.")


class InvalidCurrentPasswordError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__("Current password is incorrect.")


class InvalidManagerError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__(
            "The manager must be an active user with the Manager role.", field="managerId"
        )


class SelfManagerError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__("An employee cannot be their own manager.", field="managerId")


class ManagerCycleError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__(
            "This manager assignment would create a cycle in the reporting chain.",
            field="managerId",
        )


class ManagerHasReportsError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__(
            "This user still manages active employees. Reassign them to another manager first."
        )


class AdminRoleChangeForbiddenError(ForbiddenError):
    def __init__(self) -> None:
        super().__init__(
            "Only administrators can grant, remove or change the Admin role.", field="roles"
        )


class AdminTargetProtectedError(ForbiddenError):
    def __init__(self) -> None:
        super().__init__("Only an administrator can change another administrator.")


class RegistrationNotPendingError(ConflictError):
    def __init__(self) -> None:
        super().__init__("Only pending registrations can be approved or rejected.")


class RegistrationNotApprovedError(ConflictError):
    def __init__(self) -> None:
        super().__init__("This registration has not been approved. Approve or reject it instead.")
