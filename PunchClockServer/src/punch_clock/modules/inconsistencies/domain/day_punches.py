from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

ENTRY = "Entry"
LUNCH_START = "LunchStart"
LUNCH_END = "LunchEnd"
EXIT = "Exit"


@dataclass(frozen=True, slots=True)
class LocalPunch:
    type: str
    at: datetime


@dataclass(frozen=True, slots=True)
class DayPunches:
    user_id: UUID
    work_date: date
    punches: tuple[LocalPunch, ...]
    is_work_day: bool = True
    is_holiday: bool = False
    expected_lunch_minutes: int | None = None
    absence_kind: str | None = None

    def first_of(self, punch_type: str) -> LocalPunch | None:
        return next((punch for punch in self.punches if punch.type == punch_type), None)
