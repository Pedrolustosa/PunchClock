from typing import ClassVar

from punch_clock.shared.exceptions import BusinessRuleError, ProblemParams


class InvalidHourBankEntryError(BusinessRuleError):
    code: ClassVar[str] = "hour_bank.invalid"


class HourBankAmountOutOfRangeError(InvalidHourBankEntryError):
    code: ClassVar[str] = "hour_bank.amount_out_of_range"

    def __init__(self, min_minutes: int, max_minutes: int) -> None:
        super().__init__(f"The amount must be between {min_minutes} and {max_minutes} minutes.")
        self.min_minutes = min_minutes
        self.max_minutes = max_minutes

    @property
    def params(self) -> ProblemParams:
        return {"minMinutes": self.min_minutes, "maxMinutes": self.max_minutes}


class HourBankReasonLengthError(InvalidHourBankEntryError):
    code: ClassVar[str] = "hour_bank.reason_length"

    def __init__(self, min_length: int, max_length: int) -> None:
        super().__init__(f"The reason must have between {min_length} and {max_length} characters.")
        self.min_length = min_length
        self.max_length = max_length

    @property
    def params(self) -> ProblemParams:
        return {"minLength": self.min_length, "maxLength": self.max_length}


class FutureEntryDateError(BusinessRuleError):
    code: ClassVar[str] = "hour_bank.future_date"

    def __init__(self) -> None:
        super().__init__("The entry date cannot be in the future.", field="workDate")
