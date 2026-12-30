from punch_clock.shared.schemas import CamelModel


class PurgeResultDto(CamelModel):
    count: int
