from dataclasses import dataclass
from uuid import UUID

from punch_clock.modules.punches.domain.punch_type import PunchType


@dataclass(frozen=True, slots=True)
class RegisterPunchCommand:
    user_id: UUID
    type: PunchType
