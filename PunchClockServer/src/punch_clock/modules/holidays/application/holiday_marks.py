from collections.abc import Sequence
from datetime import date
from typing import Protocol
from uuid import UUID

from punch_clock.modules.holidays.domain.holiday_kind import HolidayKind


class HolidayMark(Protocol):
    @property
    def id(self) -> UUID: ...

    @property
    def date(self) -> date: ...

    @property
    def name(self) -> str: ...

    @property
    def kind(self) -> HolidayKind: ...


class HolidayMarkSource(Protocol):
    async def list_between(self, start: date, end: date) -> Sequence[HolidayMark]: ...


__all__ = ["HolidayKind", "HolidayMark", "HolidayMarkSource"]
