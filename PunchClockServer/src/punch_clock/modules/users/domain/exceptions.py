from punch_clock.shared.exceptions import BusinessRuleError, ConflictError, NotFoundError


class UserNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("User not found.")


class EmailAlreadyRegisteredError(ConflictError):
    def __init__(self) -> None:
        super().__init__("Email is already registered.")


class CurrentPasswordRequiredError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__("Current password is required to change the password.")


class InvalidCurrentPasswordError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__("Current password is incorrect.")
