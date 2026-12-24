from uuid import uuid4
from zoneinfo import ZoneInfo

from punch_clock.modules.adjustments.application.ports.adjustment_repository import (
    AdjustmentRepository,
)
from punch_clock.modules.closures.application.dtos.closure_preview_dto import ClosurePreviewDto
from punch_clock.modules.closures.application.dtos.closure_totals_dto import ClosureTotalsDto
from punch_clock.modules.closures.application.mappers import to_employee_snapshot_dto
from punch_clock.modules.closures.application.ports.closure_repository import (
    ClosureRepository,
)
from punch_clock.modules.closures.application.queries.preview_closure_query import (
    PreviewClosureQuery,
)
from punch_clock.modules.closures.application.responses.closure_preview_response import (
    ClosurePreviewResponse,
)
from punch_clock.modules.closures.application.snapshot_builder import SnapshotBuilder
from punch_clock.modules.closures.domain.month_key import has_ended, month_bounds
from punch_clock.shared.clock import Clock

PENDING_ADJUSTMENTS = "PendingAdjustments"
MONTH_NOT_ENDED = "MonthNotEnded"
ALREADY_CLOSED = "AlreadyClosed"
INCOMPLETE_DAYS = "IncompleteDays"


class PreviewClosureHandler:
    def __init__(
        self,
        closures: ClosureRepository,
        adjustments: AdjustmentRepository,
        builder: SnapshotBuilder,
        clock: Clock,
        time_zone: ZoneInfo,
    ) -> None:
        self._closures = closures
        self._adjustments = adjustments
        self._builder = builder
        self._clock = clock
        self._time_zone = time_zone

    async def handle(self, query: PreviewClosureQuery) -> ClosurePreviewResponse:
        first_day, last_day = month_bounds(query.month)
        today = self._clock.now().astimezone(self._time_zone).date()

        blockers: list[ClosurePreviewDto] = []
        if not has_ended(query.month, today):
            blockers.append(ClosurePreviewDto(code=MONTH_NOT_ENDED, count=0))
        if await self._closures.get_by_month(query.month) is not None:
            blockers.append(ClosurePreviewDto(code=ALREADY_CLOSED, count=1))
        pending = await self._adjustments.count_pending_in_period(first_day, last_day)
        if pending:
            blockers.append(ClosurePreviewDto(code=PENDING_ADJUSTMENTS, count=pending))

        employees = await self._builder.build(query.month, uuid4())
        incomplete = sum(item.snapshot.incomplete_days for item in employees)
        warnings = [ClosurePreviewDto(code=INCOMPLETE_DAYS, count=incomplete)] if incomplete else []
        return ClosurePreviewResponse(
            month=query.month,
            can_close=not blockers,
            blockers=blockers,
            warnings=warnings,
            employees=[to_employee_snapshot_dto(item.user, item.snapshot) for item in employees],
            totals=ClosureTotalsDto(
                expected_seconds=sum(item.snapshot.expected_seconds for item in employees),
                worked_seconds=sum(item.snapshot.worked_seconds for item in employees),
                balance_seconds=sum(item.snapshot.balance_seconds for item in employees),
            ),
        )
