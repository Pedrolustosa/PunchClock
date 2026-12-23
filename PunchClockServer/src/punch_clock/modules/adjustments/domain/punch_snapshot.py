from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from punch_clock.modules.punches.application.day_validation import PunchType


@dataclass(frozen=True, slots=True)
class PunchSnapshot:
    type: PunchType
    punched_at: datetime
    punch_id: UUID | None = None
