from typing import Protocol

from punch_clock.modules.reports.application.collected_occurrences import CollectedOccurrences
from punch_clock.modules.reports.application.queries.occurrences_query import (
    OccurrencesQuery,
)


class OccurrencesSource(Protocol):
    async def collect(self, query: OccurrencesQuery) -> CollectedOccurrences: ...
