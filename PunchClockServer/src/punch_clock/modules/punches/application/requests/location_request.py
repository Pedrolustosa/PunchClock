from pydantic import Field

from punch_clock.shared.schemas import CamelModel

MAX_ACCURACY_METERS = 100_000


class LocationRequest(CamelModel):
    latitude: float = Field(ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)
    accuracy_meters: float = Field(ge=0, le=MAX_ACCURACY_METERS, allow_inf_nan=False)
