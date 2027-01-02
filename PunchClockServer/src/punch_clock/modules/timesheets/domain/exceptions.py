from typing import ClassVar

from punch_clock.shared.exceptions import BusinessRuleError


class InvalidMonthError(BusinessRuleError):
    code: ClassVar[str] = "timesheet.invalid_month"

    def __init__(self) -> None:
        super().__init__("The month must use the YYYY-MM format.")


class FutureMonthError(BusinessRuleError):
    code: ClassVar[str] = "timesheet.future_month"

    def __init__(self) -> None:
        super().__init__("Timesheets for future months are not available.")
