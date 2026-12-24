from punch_clock.shared.exceptions import BusinessRuleError


class ReportTooLargeError(BusinessRuleError):
    def __init__(self, limit: int) -> None:
        super().__init__(
            f"The report would include more than {limit} employees. Refine the filters."
        )
        self.limit = limit


class InvalidReportPeriodError(BusinessRuleError):
    def __init__(self, message: str, field: str = "dateTo") -> None:
        super().__init__(message, field=field)


class FutureReportMonthError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__("The month cannot be in the future.", field="month")
