from datetime import datetime
from uuid import UUID

from punch_clock.modules.team_dashboard.domain.today_status import TodayStatus
from punch_clock.shared.schemas import CamelModel


class TodayEmployeeDto(CamelModel):
    user_id: UUID
    full_name: str
    email: str
    department: str | None
    status: TodayStatus
    absence_kind: str | None
    first_entry_at: datetime | None
    last_punch_at: datetime | None
    worked_seconds: int
    expected_start: str | None
