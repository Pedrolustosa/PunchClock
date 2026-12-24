from punch_clock.modules.closures.application.dtos.closure_dto import ClosureDto
from punch_clock.shared.schemas import CamelModel


class ClosuresResponse(CamelModel):
    items: list[ClosureDto]
