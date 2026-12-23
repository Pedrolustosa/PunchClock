from datetime import date

from punch_clock.shared.exceptions import BusinessRuleError, ConflictError, NotFoundError


class InvalidAbsenceError(BusinessRuleError):
    pass


class AbsenceOutOfRangeError(BusinessRuleError):
    def __init__(self, earliest: date, latest: date) -> None:
        super().__init__(
            f"The start date must be between {earliest.isoformat()} and {latest.isoformat()}.",
            field="startDate",
        )


class AbsenceOverlapError(ConflictError):
    def __init__(self) -> None:
        super().__init__("The employee already has an absence in part of this period.")


class AbsenceNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Absence not found.")
