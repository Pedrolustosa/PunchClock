from punch_clock.shared.exceptions import BusinessRuleError, ConflictError, NotFoundError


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
