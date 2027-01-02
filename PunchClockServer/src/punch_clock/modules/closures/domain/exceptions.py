from typing import ClassVar

from punch_clock.shared.exceptions import (
    BusinessRuleError,
    ConflictError,
    NotFoundError,
    ProblemParams,
)


class MonthNotEndedError(BusinessRuleError):
    code: ClassVar[str] = "closure.month_not_ended"

    def __init__(self) -> None:
        super().__init__("Only months before the current month can be closed.", field="month")


class ClosureBlockedError(BusinessRuleError):
    code: ClassVar[str] = "closure.pending_adjustments"

    def __init__(self, pending: int) -> None:
        super().__init__(
            f"The month has {pending} pending adjustment request(s). "
            "Approve or reject them before closing.",
            field="month",
        )
        self.pending = pending

    @property
    def params(self) -> ProblemParams:
        return {"pending": self.pending}


class MonthAlreadyClosedError(ConflictError):
    code: ClassVar[str] = "closure.already_closed"

    def __init__(self, month: str) -> None:
        super().__init__(f"The month {month} is already closed.", field="month")
        self.month = month

    @property
    def params(self) -> ProblemParams:
        return {"month": self.month}


class ClosureNotFoundError(NotFoundError):
    code: ClassVar[str] = "closure.not_found"

    def __init__(self) -> None:
        super().__init__("Month closure not found.")
