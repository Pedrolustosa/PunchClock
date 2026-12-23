from punch_clock.shared.exceptions import BusinessRuleError


class InvalidMonthError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__("The month must use the YYYY-MM format.")


class FutureMonthError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__("Timesheets for future months are not available.")
