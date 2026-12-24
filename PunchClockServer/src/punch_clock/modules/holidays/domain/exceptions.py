from punch_clock.shared.exceptions import BusinessRuleError, ConflictError, NotFoundError


class InvalidHolidayError(BusinessRuleError):
    pass


class HolidayAlreadyExistsError(ConflictError):
    def __init__(self) -> None:
        super().__init__("There is already a holiday on this date.", field="date")


class HolidayNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Holiday not found.")
