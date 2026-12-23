from collections.abc import Sequence

from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.shared.exceptions import BusinessRuleError, ForbiddenError


class InvalidPunchSequenceError(BusinessRuleError):
    def __init__(self, attempted: PunchType, allowed: Sequence[PunchType]) -> None:
        if not allowed:
            super().__init__(f"Cannot register '{attempted}': today's workday is already complete.")
            return
        expected = " or ".join(f"'{punch_type}'" for punch_type in allowed)
        super().__init__(f"Cannot register '{attempted}' now. Expected {expected}.")


class PunchAlreadyRegisteredError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__("This punch type has already been registered today.")


class InactiveUserPunchError(ForbiddenError):
    def __init__(self) -> None:
        super().__init__("Inactive users cannot register punches.")
