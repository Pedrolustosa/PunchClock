from punch_clock.modules.closures.application.dtos.closure_preview_dto import ClosurePreviewDto
from punch_clock.modules.closures.application.dtos.closure_totals_dto import ClosureTotalsDto
from punch_clock.modules.closures.application.dtos.employee_snapshot_dto import (
    EmployeeSnapshotDto,
)
from punch_clock.shared.schemas import CamelModel


class ClosurePreviewResponse(CamelModel):
    month: str
    can_close: bool
    blockers: list[ClosurePreviewDto]
    warnings: list[ClosurePreviewDto]
    employees: list[EmployeeSnapshotDto]
    totals: ClosureTotalsDto
