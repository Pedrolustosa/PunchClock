from collections.abc import Sequence
from typing import ClassVar

from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.shared.exceptions import BusinessRuleError, ForbiddenError, ProblemParams


class InvalidPunchSequenceError(BusinessRuleError):
    code: ClassVar[str] = "punch.invalid_sequence"

    def __init__(
        self, attempted: PunchType, allowed: Sequence[PunchType], message: str | None = None
    ) -> None:
        expected = " or ".join(f"'{punch_type}'" for punch_type in allowed)
        super().__init__(message or f"Cannot register '{attempted}' now. Expected {expected}.")
        self.attempted = attempted
        self.allowed = tuple(allowed)

    @property
    def params(self) -> ProblemParams:
        return {
            "attempted": str(self.attempted),
            "expected": ",".join(str(punch_type) for punch_type in self.allowed),
        }


class WorkdayCompleteError(InvalidPunchSequenceError):
    code: ClassVar[str] = "punch.workday_complete"

    def __init__(self, attempted: PunchType) -> None:
        super().__init__(
            attempted, (), f"Cannot register '{attempted}': today's workday is already complete."
        )

    @property
    def params(self) -> ProblemParams:
        return {"attempted": str(self.attempted)}


class PunchAlreadyRegisteredError(BusinessRuleError):
    code: ClassVar[str] = "punch.already_registered"

    def __init__(self) -> None:
        super().__init__("This punch type has already been registered today.")


class InactiveUserPunchError(ForbiddenError):
    code: ClassVar[str] = "punch.inactive_user"

    def __init__(self) -> None:
        super().__init__("Inactive users cannot register punches.")
