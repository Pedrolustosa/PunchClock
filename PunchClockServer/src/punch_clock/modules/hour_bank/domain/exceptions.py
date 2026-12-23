from punch_clock.shared.exceptions import BusinessRuleError


class InvalidHourBankEntryError(BusinessRuleError):
    pass


class FutureEntryDateError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__("The entry date cannot be in the future.", field="workDate")
