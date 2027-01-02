from datetime import datetime

from punch_clock.shared.schemas import CamelModel


class AnonymizationResultDto(CamelModel):
    anonymized_at: datetime
    tables: dict[str, int]
    retention_overridden: bool
