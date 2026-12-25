from punch_clock.shared.schemas import CamelModel


class OccurrenceCountsDto(CamelModel):
    unjustified_absence: int
    late: int
    early_leave: int
    incomplete_day: int
