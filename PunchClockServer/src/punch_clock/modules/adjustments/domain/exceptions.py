from datetime import date

from punch_clock.shared.exceptions import BusinessRuleError, ConflictError, NotFoundError


class InvalidAdjustmentError(BusinessRuleError):
    pass


class AdjustmentOutOfWindowError(BusinessRuleError):
    def __init__(self, earliest: date, latest: date) -> None:
        super().__init__(
            f"The day must be between {earliest.isoformat()} and {latest.isoformat()}.",
            field="workDate",
        )


class AdjustmentNotPendingError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__("Only pending requests can be cancelled.")


class DuplicatePendingAdjustmentError(ConflictError):
    def __init__(self) -> None:
        super().__init__("There is already a pending request for this punch.")


class AdjustmentNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Adjustment request not found.")


class TargetPunchNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Punch not found.", field="punchId")
