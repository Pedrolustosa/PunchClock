from punch_clock.modules.closures.application.dtos.closure_dto import ClosureDto
from punch_clock.modules.closures.application.dtos.employee_snapshot_dto import (
    EmployeeSnapshotDto,
)
from punch_clock.shared.schemas import CamelModel


class ClosureDetailResponse(CamelModel):
    closure: ClosureDto
    employees: list[EmployeeSnapshotDto]
