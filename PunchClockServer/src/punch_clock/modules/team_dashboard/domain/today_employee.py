from dataclasses import dataclass
from datetime import datetime, time
from uuid import UUID

from punch_clock.modules.team_dashboard.domain.today_status import TodayStatus


@dataclass(frozen=True, slots=True)
class TodayEmployee:
    user_id: UUID
    full_name: str
    email: str
    department: str | None
    status: TodayStatus
    absence_kind: str | None
    first_entry_at: datetime | None
    last_punch_at: datetime | None
    worked_seconds: int
    expected_start: time | None
