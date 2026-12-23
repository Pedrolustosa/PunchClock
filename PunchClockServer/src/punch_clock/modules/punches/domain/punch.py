from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from punch_clock.modules.punches.domain.punch_origin import PunchOrigin
from punch_clock.modules.punches.domain.punch_type import PunchType


@dataclass(frozen=True, slots=True)
class Punch:
    id: UUID
    user_id: UUID
    type: PunchType
    punched_at: datetime
    work_date: date
    origin: PunchOrigin = PunchOrigin.CLOCK
