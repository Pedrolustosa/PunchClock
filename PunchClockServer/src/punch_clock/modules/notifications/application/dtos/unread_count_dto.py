from punch_clock.shared.schemas import CamelModel


class UnreadCountDto(CamelModel):
    count: int
