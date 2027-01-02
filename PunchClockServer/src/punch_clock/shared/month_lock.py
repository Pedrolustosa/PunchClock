from datetime import date
from typing import ClassVar, Protocol

from punch_clock.shared.exceptions import ConflictError, ProblemParams


class MonthClosedError(ConflictError):
    code: ClassVar[str] = "month.closed"

    def __init__(self, month: str) -> None:
        super().__init__(f"The month {month} is closed and cannot be changed.", field="month")
        self.month = month

    @property
    def params(self) -> ProblemParams:
        return {"month": self.month}


class MonthLock(Protocol):
    async def ensure_open(self, day: date) -> None: ...

    async def ensure_period_open(self, start: date, end: date) -> None: ...

    async def is_closed(self, day: date) -> bool: ...
