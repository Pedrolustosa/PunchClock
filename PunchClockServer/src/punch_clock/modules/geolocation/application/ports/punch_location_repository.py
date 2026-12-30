from collections.abc import Collection
from datetime import date
from typing import Protocol
from uuid import UUID

from punch_clock.modules.geolocation.domain.punch_location import (
    PunchLocation,
    PunchLocationRecord,
)
from punch_clock.shared.geolocation import LocationStatus, LocationSummary


class PunchLocationRepository(Protocol):
    async def add(self, location: PunchLocation) -> None: ...

    async def get_summaries(self, punch_ids: Collection[UUID]) -> dict[UUID, LocationSummary]: ...

    async def search(
        self,
        user_ids: Collection[UUID],
        from_: date,
        to: date,
        status: LocationStatus | None,
        page: int,
        page_size: int,
    ) -> tuple[list[PunchLocationRecord], int]: ...

    async def purge_coordinates(self, before_date: date) -> int: ...
