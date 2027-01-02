from datetime import date
from typing import ClassVar

from punch_clock.shared.exceptions import (
    BusinessRuleError,
    ConflictError,
    NotFoundError,
    ProblemParams,
)


class InvalidAbsenceError(BusinessRuleError):
    code: ClassVar[str] = "absence.invalid"


class AbsenceEndBeforeStartError(InvalidAbsenceError):
    code: ClassVar[str] = "absence.end_before_start"

    def __init__(self) -> None:
        super().__init__("The end date cannot be before the start date.", field="endDate")


class AbsencePeriodTooLongError(InvalidAbsenceError):
    code: ClassVar[str] = "absence.period_too_long"

    def __init__(self, max_days: int) -> None:
        super().__init__(f"The period cannot exceed {max_days} days.", field="endDate")
        self.max_days = max_days

    @property
    def params(self) -> ProblemParams:
        return {"maxDays": self.max_days}


class AbsenceNoteTooLongError(InvalidAbsenceError):
    code: ClassVar[str] = "absence.note_too_long"

    def __init__(self, max_length: int) -> None:
        super().__init__(f"The note must have at most {max_length} characters.", field="note")
        self.max_length = max_length

    @property
    def params(self) -> ProblemParams:
        return {"maxLength": self.max_length}


class AbsenceOutOfRangeError(BusinessRuleError):
    code: ClassVar[str] = "absence.out_of_range"

    def __init__(self, earliest: date, latest: date) -> None:
        super().__init__(
            f"The start date must be between {earliest.isoformat()} and {latest.isoformat()}.",
            field="startDate",
        )
        self.earliest = earliest
        self.latest = latest

    @property
    def params(self) -> ProblemParams:
        return {"earliest": self.earliest.isoformat(), "latest": self.latest.isoformat()}


class AbsenceOverlapError(ConflictError):
    code: ClassVar[str] = "absence.overlap"

    def __init__(self) -> None:
        super().__init__("The employee already has an absence in part of this period.")


class AbsenceNotFoundError(NotFoundError):
    code: ClassVar[str] = "absence.not_found"

    def __init__(self) -> None:
        super().__init__("Absence not found.")
