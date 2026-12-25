from datetime import date
from uuid import UUID

from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode
from punch_clock.shared.schemas import CamelModel


class ExplainFindingRequest(CamelModel):
    user_id: UUID
    work_date: date
    code: InconsistencyCode
