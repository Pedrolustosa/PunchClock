from datetime import date
from typing import Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from punch_clock.shared.geolocation import LocationStatus
from punch_clock.shared.schemas import CamelModel

MAX_PERIOD_DAYS = 31


class ListPunchLocationsParams(CamelModel):
    date_from: date | None = Field(default=None, alias="from")
    date_to: date | None = Field(default=None, alias="to")
    user_id: UUID | None = None
    status: LocationStatus | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=100)

    @field_validator("status")
    @classmethod
    def reject_not_collected(cls, value: LocationStatus | None) -> LocationStatus | None:
        if value == LocationStatus.NOT_COLLECTED:
            raise ValueError("Use Inside, Outside or LowAccuracy.")
        return value

    @model_validator(mode="after")
    def check_period(self) -> Self:
        if self.date_from is not None and self.date_to is not None:
            if self.date_from > self.date_to:
                raise ValueError("'from' cannot be after 'to'.")
            if (self.date_to - self.date_from).days + 1 > MAX_PERIOD_DAYS:
                raise ValueError(f"The period cannot exceed {MAX_PERIOD_DAYS} days.")
        return self
