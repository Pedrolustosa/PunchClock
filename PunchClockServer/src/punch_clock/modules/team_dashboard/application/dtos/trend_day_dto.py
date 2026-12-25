import datetime

from punch_clock.shared.schemas import CamelModel


class TrendDayDto(CamelModel):
    date: datetime.date
    weekday: str
    present: int
    absent: int
    excused: int
