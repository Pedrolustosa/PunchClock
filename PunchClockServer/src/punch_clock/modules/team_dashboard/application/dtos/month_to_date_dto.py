from punch_clock.modules.team_dashboard.application.dtos.occurrence_counts_dto import (
    OccurrenceCountsDto,
)
from punch_clock.shared.schemas import CamelModel


class MonthToDateDto(CamelModel):
    expected_seconds: int
    worked_seconds: int
    balance_seconds: int
    occurrences: OccurrenceCountsDto
