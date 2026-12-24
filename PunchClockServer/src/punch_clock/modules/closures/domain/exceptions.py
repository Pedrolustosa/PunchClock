from punch_clock.shared.exceptions import BusinessRuleError, ConflictError, NotFoundError


class MonthNotEndedError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__("Only months before the current month can be closed.", field="month")


class ClosureBlockedError(BusinessRuleError):
    def __init__(self, pending: int) -> None:
        super().__init__(
            f"The month has {pending} pending adjustment request(s). "
            "Approve or reject them before closing.",
            field="month",
        )
        self.pending = pending


class MonthAlreadyClosedError(ConflictError):
    def __init__(self, month: str) -> None:
        super().__init__(f"The month {month} is already closed.", field="month")


class ClosureNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Month closure not found.")
