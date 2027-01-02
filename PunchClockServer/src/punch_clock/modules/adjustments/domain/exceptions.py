from datetime import date
from typing import ClassVar

from punch_clock.shared.exceptions import (
    BusinessRuleError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ProblemParams,
)


class InvalidAdjustmentError(BusinessRuleError):
    code: ClassVar[str] = "adjustment.invalid"


class AdjustmentPunchTypeRequiredError(InvalidAdjustmentError):
    code: ClassVar[str] = "adjustment.punch_type_required"

    def __init__(self) -> None:
        super().__init__("The punch type is required to add a punch.")


class AdjustmentPunchIdNotAllowedError(InvalidAdjustmentError):
    code: ClassVar[str] = "adjustment.punch_id_not_allowed"

    def __init__(self) -> None:
        super().__init__("A punch id cannot be informed to add a punch.")


class AdjustmentTargetRequiredError(InvalidAdjustmentError):
    code: ClassVar[str] = "adjustment.target_required"

    def __init__(self) -> None:
        super().__init__("The punch to adjust is required.")


class AdjustmentTimeNotAllowedError(InvalidAdjustmentError):
    code: ClassVar[str] = "adjustment.time_not_allowed"

    def __init__(self) -> None:
        super().__init__("A time cannot be informed to remove a punch.")


class AdjustmentTimeRequiredError(InvalidAdjustmentError):
    code: ClassVar[str] = "adjustment.time_required"

    def __init__(self) -> None:
        super().__init__("The requested time is required.")


class AdjustmentFutureTimeError(InvalidAdjustmentError):
    code: ClassVar[str] = "adjustment.future_time"

    def __init__(self) -> None:
        super().__init__("The requested time cannot be in the future.", field="requestedTime")


class AdjustmentReasonLengthError(InvalidAdjustmentError):
    code: ClassVar[str] = "adjustment.reason_length"

    def __init__(self, min_length: int, max_length: int) -> None:
        super().__init__(f"The reason must have between {min_length} and {max_length} characters.")
        self.min_length = min_length
        self.max_length = max_length

    @property
    def params(self) -> ProblemParams:
        return {"minLength": self.min_length, "maxLength": self.max_length}


class AdjustmentNoteTooLongError(InvalidAdjustmentError):
    code: ClassVar[str] = "adjustment.note_too_long"

    def __init__(self, max_length: int) -> None:
        super().__init__(f"The note must have at most {max_length} characters.", field="note")
        self.max_length = max_length

    @property
    def params(self) -> ProblemParams:
        return {"maxLength": self.max_length}


class AdjustmentRejectionNoteLengthError(InvalidAdjustmentError):
    code: ClassVar[str] = "adjustment.rejection_note_length"

    def __init__(self, min_length: int, max_length: int) -> None:
        super().__init__(
            f"The note must have between {min_length} and {max_length} characters.",
            field="note",
        )
        self.min_length = min_length
        self.max_length = max_length

    @property
    def params(self) -> ProblemParams:
        return {"minLength": self.min_length, "maxLength": self.max_length}


class AdjustmentPunchDayMismatchError(InvalidAdjustmentError):
    code: ClassVar[str] = "adjustment.punch_day_mismatch"

    def __init__(self) -> None:
        super().__init__("The punch does not belong to the informed day.", field="workDate")


class AdjustmentTargetNotInDayError(InvalidAdjustmentError):
    code: ClassVar[str] = "adjustment.target_not_in_day"

    def __init__(self) -> None:
        super().__init__("The punch to adjust is not part of this day.")


class AdjustmentInvalidDayError(InvalidAdjustmentError):
    code: ClassVar[str] = "adjustment.invalid_day"


class AdjustmentOutOfWindowError(BusinessRuleError):
    code: ClassVar[str] = "adjustment.out_of_window"

    def __init__(self, earliest: date, latest: date) -> None:
        super().__init__(
            f"The day must be between {earliest.isoformat()} and {latest.isoformat()}.",
            field="workDate",
        )
        self.earliest = earliest
        self.latest = latest

    @property
    def params(self) -> ProblemParams:
        return {"earliest": self.earliest.isoformat(), "latest": self.latest.isoformat()}


class AdjustmentNotPendingError(BusinessRuleError):
    code: ClassVar[str] = "adjustment.not_pending"

    def __init__(self, message: str = "Only pending requests can be cancelled.") -> None:
        super().__init__(message)


class AdjustmentAlreadyDecidedError(AdjustmentNotPendingError):
    code: ClassVar[str] = "adjustment.already_decided"

    def __init__(self) -> None:
        super().__init__("Only pending requests can be decided.")


class DuplicatePendingAdjustmentError(ConflictError):
    code: ClassVar[str] = "adjustment.duplicate_pending"

    def __init__(self) -> None:
        super().__init__("There is already a pending request for this punch.")


class AdjustmentNotFoundError(NotFoundError):
    code: ClassVar[str] = "adjustment.not_found"

    def __init__(self) -> None:
        super().__init__("Adjustment request not found.")


class TargetPunchNotFoundError(NotFoundError):
    code: ClassVar[str] = "adjustment.punch_not_found"

    def __init__(self) -> None:
        super().__init__("Punch not found.", field="punchId")


class CannotDecideOwnAdjustmentError(ForbiddenError):
    code: ClassVar[str] = "adjustment.own_request"

    def __init__(self) -> None:
        super().__init__("You cannot approve or reject your own adjustment request.")


class AdjustmentNotApplicableError(BusinessRuleError):
    code: ClassVar[str] = "adjustment.not_applicable"

    def __init__(self, reason: str) -> None:
        super().__init__(f"The adjustment can no longer be applied: {reason}")
