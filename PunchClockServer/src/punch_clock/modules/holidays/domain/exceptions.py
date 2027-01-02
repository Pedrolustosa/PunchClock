from datetime import date
from typing import ClassVar

from punch_clock.shared.exceptions import (
    BusinessRuleError,
    ConflictError,
    NotFoundError,
    ProblemParams,
)


class InvalidHolidayError(BusinessRuleError):
    code: ClassVar[str] = "holiday.invalid"


class HolidayDateOutOfRangeError(InvalidHolidayError):
    code: ClassVar[str] = "holiday.date_out_of_range"

    def __init__(self, earliest: date, latest: date) -> None:
        super().__init__(
            f"The date must be between {earliest.isoformat()} and {latest.isoformat()}.",
            field="date",
        )
        self.earliest = earliest
        self.latest = latest

    @property
    def params(self) -> ProblemParams:
        return {"earliest": self.earliest.isoformat(), "latest": self.latest.isoformat()}


class HolidayNameLengthError(InvalidHolidayError):
    code: ClassVar[str] = "holiday.name_length"

    def __init__(self, min_length: int, max_length: int) -> None:
        super().__init__(
            f"The name must have between {min_length} and {max_length} characters.",
            field="name",
        )
        self.min_length = min_length
        self.max_length = max_length

    @property
    def params(self) -> ProblemParams:
        return {"minLength": self.min_length, "maxLength": self.max_length}


class HolidayAlreadyExistsError(ConflictError):
    code: ClassVar[str] = "holiday.already_exists"

    def __init__(self) -> None:
        super().__init__("There is already a holiday on this date.", field="date")


class HolidayNotFoundError(NotFoundError):
    code: ClassVar[str] = "holiday.not_found"

    def __init__(self) -> None:
        super().__init__("Holiday not found.")
