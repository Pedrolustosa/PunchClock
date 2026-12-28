from dataclasses import dataclass
from uuid import UUID

MAX_NAME_LENGTH = 80
MIN_RADIUS_METERS = 20
MAX_RADIUS_METERS = 5000
MAX_WORK_SITES = 50


def normalize_site_name(name: str) -> str:
    return " ".join(name.split()).casefold()


@dataclass(frozen=True, slots=True)
class WorkSite:
    id: UUID
    name: str
    latitude: float
    longitude: float
    radius_meters: int
    is_active: bool = True

    @property
    def name_normalized(self) -> str:
        return normalize_site_name(self.name)
