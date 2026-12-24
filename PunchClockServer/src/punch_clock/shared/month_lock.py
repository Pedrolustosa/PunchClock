from datetime import date
from typing import Protocol

from punch_clock.shared.exceptions import ConflictError


class MonthClosedError(ConflictError):
    def __init__(self, month: str) -> None:
        super().__init__(f"The month {month} is closed and cannot be changed.", field="month")
        self.month = month


class MonthLock(Protocol):
    async def ensure_open(self, day: date) -> None: ...

    async def ensure_period_open(self, start: date, end: date) -> None: ...

    async def is_closed(self, day: date) -> bool: ...
