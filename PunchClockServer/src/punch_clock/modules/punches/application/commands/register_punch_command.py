from dataclasses import dataclass
from uuid import UUID

from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.shared.geolocation import LocationInput


@dataclass(frozen=True, slots=True)
class RegisterPunchCommand:
    user_id: UUID
    type: PunchType
    location: LocationInput | None = None
