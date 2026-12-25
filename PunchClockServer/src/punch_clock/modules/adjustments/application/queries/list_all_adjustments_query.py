from dataclasses import dataclass, field

from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.shared.team_access import Actor


@dataclass(frozen=True, slots=True)
class ListAllAdjustmentsQuery:
    status: AdjustmentStatus | None
    search: str | None
    page: int
    page_size: int
    actor: Actor = field(kw_only=True)
