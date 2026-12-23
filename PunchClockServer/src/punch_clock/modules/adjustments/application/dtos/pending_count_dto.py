from punch_clock.shared.schemas import CamelModel


class PendingCountDto(CamelModel):
    count: int
