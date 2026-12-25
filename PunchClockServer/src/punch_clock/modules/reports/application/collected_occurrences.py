from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from punch_clock.modules.reports.application.dtos.occurrence_dto import OccurrenceDto
from punch_clock.modules.reports.application.mappers import to_occurrence_dto
from punch_clock.modules.reports.domain.occurrences import Occurrence, OccurrenceType
from punch_clock.modules.users.domain.user import User


@dataclass(frozen=True, slots=True)
class CollectedOccurrences:
    occurrences: list[Occurrence]
    employees: Mapping[UUID, User]
    summary: dict[OccurrenceType, int]

    @property
    def total(self) -> int:
        return len(self.occurrences)

    def items(self, start: int = 0, stop: int | None = None) -> list[OccurrenceDto]:
        return [
            to_occurrence_dto(occurrence, self.employees)
            for occurrence in self.occurrences[start:stop]
        ]
