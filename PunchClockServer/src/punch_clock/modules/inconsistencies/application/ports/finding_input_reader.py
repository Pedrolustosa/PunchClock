from collections.abc import Collection
from dataclasses import dataclass, field
from datetime import date
from typing import Protocol
from uuid import UUID

from punch_clock.modules.inconsistencies.domain.day_punches import DayPunches


@dataclass(frozen=True, slots=True)
class FindingInput:
    days: list[DayPunches] = field(default_factory=list)
    history: list[DayPunches] = field(default_factory=list)


class FindingInputReader(Protocol):
    async def read(
        self, user_ids: Collection[UUID], date_from: date, date_to: date
    ) -> FindingInput: ...
