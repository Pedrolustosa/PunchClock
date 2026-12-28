from collections.abc import Collection
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Protocol
from uuid import UUID


class LocationStatus(StrEnum):
    INSIDE = "Inside"
    OUTSIDE = "Outside"
    LOW_ACCURACY = "LowAccuracy"
    NOT_COLLECTED = "NotCollected"


@dataclass(frozen=True, slots=True)
class LocationInput:
    latitude: float
    longitude: float
    accuracy_meters: float


@dataclass(frozen=True, slots=True)
class LocationOutcome:
    status: LocationStatus
    site_id: UUID | None = None
    site_name: str | None = None
    distance_meters: int | None = None
    accuracy_meters: int | None = None
    latitude: float | None = None
    longitude: float | None = None


NOT_COLLECTED = LocationOutcome(status=LocationStatus.NOT_COLLECTED)


@dataclass(frozen=True, slots=True)
class LocationSummary:
    status: LocationStatus
    site_name: str | None = None


NOT_COLLECTED_SUMMARY = LocationSummary(status=LocationStatus.NOT_COLLECTED)


class PunchLocationPolicy(Protocol):
    async def evaluate(self, user_id: UUID, location: LocationInput | None) -> LocationOutcome: ...

    async def attach(
        self, punch_id: UUID, user_id: UUID, work_date: date, outcome: LocationOutcome
    ) -> None: ...


class PunchLocationReader(Protocol):
    async def get_for_punches(self, punch_ids: Collection[UUID]) -> dict[UUID, LocationSummary]: ...
