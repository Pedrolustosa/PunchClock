from punch_clock.shared.schemas import CamelModel


class ClosurePreviewDto(CamelModel):
    code: str
    count: int
