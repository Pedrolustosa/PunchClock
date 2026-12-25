from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, slots=True)
class TrendDay:
    day: date
    weekday: str
    present: int
    absent: int
    excused: int

    @property
    def total(self) -> int:
        return self.present + self.absent + self.excused
