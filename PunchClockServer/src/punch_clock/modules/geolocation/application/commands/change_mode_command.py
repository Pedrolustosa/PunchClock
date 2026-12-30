from dataclasses import dataclass
from uuid import UUID

from punch_clock.modules.geolocation.domain.geolocation_mode import GeolocationMode


@dataclass(frozen=True, slots=True)
class ChangeModeCommand:
    actor_id: UUID
    mode: GeolocationMode
