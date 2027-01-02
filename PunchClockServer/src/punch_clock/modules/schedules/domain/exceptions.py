from typing import ClassVar

from punch_clock.shared.exceptions import BusinessRuleError, ProblemParams, UnprocessableError


class InvalidWorkScheduleError(BusinessRuleError):
    code: ClassVar[str] = "schedule.invalid"


class ScheduleEndBeforeStartError(InvalidWorkScheduleError):
    code: ClassVar[str] = "schedule.end_before_start"

    def __init__(self) -> None:
        super().__init__("The end time must be after the start time.")


class ScheduleLunchOutOfRangeError(InvalidWorkScheduleError):
    code: ClassVar[str] = "schedule.lunch_out_of_range"

    def __init__(self, max_minutes: int) -> None:
        super().__init__(f"Lunch must be between 0 and {max_minutes} minutes.")
        self.max_minutes = max_minutes

    @property
    def params(self) -> ProblemParams:
        return {"maxMinutes": self.max_minutes}


class ScheduleLunchTooLongError(InvalidWorkScheduleError):
    code: ClassVar[str] = "schedule.lunch_too_long"

    def __init__(self) -> None:
        super().__init__("Lunch must be shorter than the time between start and end.")


class ScheduleToleranceOutOfRangeError(InvalidWorkScheduleError):
    code: ClassVar[str] = "schedule.tolerance_out_of_range"

    def __init__(self, max_minutes: int) -> None:
        super().__init__(f"Tolerance must be between 0 and {max_minutes} minutes.")
        self.max_minutes = max_minutes

    @property
    def params(self) -> ProblemParams:
        return {"maxMinutes": self.max_minutes}


class ScheduleWorkDaysRequiredError(InvalidWorkScheduleError):
    code: ClassVar[str] = "schedule.work_days_required"

    def __init__(self) -> None:
        super().__init__("At least one work day is required.")


class EffectiveDateTooFarError(UnprocessableError):
    code: ClassVar[str] = "schedule.effective_date_too_far"

    def __init__(self, days: int) -> None:
        super().__init__(
            f"The schedule cannot start more than {days} days from today.", field="effectiveFrom"
        )
        self.days = days

    @property
    def params(self) -> ProblemParams:
        return {"maxDays": self.days}
