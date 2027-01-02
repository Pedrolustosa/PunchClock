from typing import ClassVar

from punch_clock.shared.exceptions import BusinessRuleError, ProblemParams


class ReportTooLargeError(BusinessRuleError):
    code: ClassVar[str] = "report.too_large"

    def __init__(self, limit: int) -> None:
        super().__init__(
            f"The report would include more than {limit} employees. Refine the filters."
        )
        self.limit = limit

    @property
    def params(self) -> ProblemParams:
        return {"maxEmployees": self.limit}


class InvalidReportPeriodError(BusinessRuleError):
    code: ClassVar[str] = "report.invalid_period"

    def __init__(self, message: str, field: str = "dateTo") -> None:
        super().__init__(message, field=field)


class ReportPeriodReversedError(InvalidReportPeriodError):
    code: ClassVar[str] = "report.period_reversed"

    def __init__(self) -> None:
        super().__init__("'dateFrom' cannot be after 'dateTo'.", field="dateFrom")


class ReportPeriodTooLongError(InvalidReportPeriodError):
    code: ClassVar[str] = "report.period_too_long"

    def __init__(self, max_days: int) -> None:
        super().__init__(f"The period cannot exceed {max_days} days.")
        self.max_days = max_days

    @property
    def params(self) -> ProblemParams:
        return {"maxDays": self.max_days}


class ReportPeriodInFutureError(InvalidReportPeriodError):
    code: ClassVar[str] = "report.period_in_future"

    def __init__(self) -> None:
        super().__init__("'dateTo' cannot be in the future.")


class FutureReportMonthError(BusinessRuleError):
    code: ClassVar[str] = "report.future_month"

    def __init__(self) -> None:
        super().__init__("The month cannot be in the future.", field="month")
