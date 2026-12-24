from datetime import date

from punch_clock.modules.closures.application.ports.closure_repository import (
    ClosureRepository,
)
from punch_clock.modules.closures.domain.month_key import month_of, months_between
from punch_clock.shared.month_lock import MonthClosedError


class MonthLockService:
    def __init__(self, closures: ClosureRepository) -> None:
        self._closures = closures

    async def is_closed(self, day: date) -> bool:
        return await self._closures.get_by_month(month_of(day)) is not None

    async def ensure_open(self, day: date) -> None:
        if await self.is_closed(day):
            raise MonthClosedError(month_of(day))

    async def ensure_period_open(self, start: date, end: date) -> None:
        for month in months_between(start, end):
            if await self._closures.get_by_month(month) is not None:
                raise MonthClosedError(month)
