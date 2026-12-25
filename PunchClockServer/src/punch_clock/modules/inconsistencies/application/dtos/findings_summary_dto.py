from punch_clock.shared.schemas import CamelModel


class FindingsSummaryDto(CamelModel):
    total: int
    by_severity: dict[str, int]
    by_code: dict[str, int]
