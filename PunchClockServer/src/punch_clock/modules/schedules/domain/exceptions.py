from punch_clock.shared.exceptions import BusinessRuleError, UnprocessableError


class InvalidWorkScheduleError(BusinessRuleError):
    pass


class EffectiveDateTooFarError(UnprocessableError):
    def __init__(self, days: int) -> None:
        super().__init__(
            f"The schedule cannot start more than {days} days from today.", field="effectiveFrom"
        )
