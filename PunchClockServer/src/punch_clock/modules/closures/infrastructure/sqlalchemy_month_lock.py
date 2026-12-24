from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.closures.application.handlers.month_lock_service import (
    MonthLockService,
)
from punch_clock.modules.closures.infrastructure.closure_repository import (
    SqlAlchemyClosureRepository,
)


class SqlAlchemyMonthLock:
    def __init__(self, session: AsyncSession) -> None:
        self._service = MonthLockService(SqlAlchemyClosureRepository(session))

    async def ensure_open(self, day: date) -> None:
        await self._service.ensure_open(day)

    async def ensure_period_open(self, start: date, end: date) -> None:
        await self._service.ensure_period_open(start, end)

    async def is_closed(self, day: date) -> bool:
        return await self._service.is_closed(day)
