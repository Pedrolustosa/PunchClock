from datetime import date

from punch_clock.shared.exceptions import (
    BusinessRuleError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)


class InvalidAdjustmentError(BusinessRuleError):
    pass


class AdjustmentOutOfWindowError(BusinessRuleError):
    def __init__(self, earliest: date, latest: date) -> None:
        super().__init__(
            f"The day must be between {earliest.isoformat()} and {latest.isoformat()}.",
            field="workDate",
        )


class AdjustmentNotPendingError(BusinessRuleError):
    def __init__(self, action: str = "cancelled") -> None:
        super().__init__(f"Only pending requests can be {action}.")


class DuplicatePendingAdjustmentError(ConflictError):
    def __init__(self) -> None:
        super().__init__("There is already a pending request for this punch.")


class AdjustmentNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Adjustment request not found.")


class TargetPunchNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Punch not found.", field="punchId")


class CannotDecideOwnAdjustmentError(ForbiddenError):
    def __init__(self) -> None:
        super().__init__("You cannot approve or reject your own adjustment request.")


class AdjustmentNotApplicableError(BusinessRuleError):
    def __init__(self, reason: str) -> None:
        super().__init__(f"The adjustment can no longer be applied: {reason}")
