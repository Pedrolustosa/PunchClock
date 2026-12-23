import re
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Self

from punch_clock.modules.timesheets.domain.exceptions import InvalidMonthError

MONTH_PATTERN = re.compile(r"([0-9]{4})-(0[1-9]|1[0-2])")


@dataclass(frozen=True, slots=True)
class MonthPeriod:
    year: int
    month: int

    def __post_init__(self) -> None:
        if not 1 <= self.year <= 9999 or not 1 <= self.month <= 12:
            raise InvalidMonthError()

    @classmethod
    def parse(cls, value: str) -> Self:
        match = MONTH_PATTERN.fullmatch(value)
        if match is None:
            raise InvalidMonthError()
        return cls(year=int(match[1]), month=int(match[2]))

    @classmethod
    def containing(cls, day: date) -> Self:
        return cls(year=day.year, month=day.month)

    @property
    def first_day(self) -> date:
        return date(self.year, self.month, 1)

    @property
    def last_day(self) -> date:
        return date(self.year, self.month, monthrange(self.year, self.month)[1])

    def days(self) -> list[date]:
        count = (self.last_day - self.first_day).days + 1
        return [self.first_day + timedelta(days=offset) for offset in range(count)]

    def __str__(self) -> str:
        return f"{self.year:04d}-{self.month:02d}"
