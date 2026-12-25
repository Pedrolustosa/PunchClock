from punch_clock.modules.adjustments.application.ports.adjustment_repository import (
    AdjustmentRepository,
)
from punch_clock.shared.team_access import TeamScope


async def count_pending_in_scope(adjustments: AdjustmentRepository, scope: TeamScope) -> int:
    return await adjustments.count_pending(scope.restriction())
