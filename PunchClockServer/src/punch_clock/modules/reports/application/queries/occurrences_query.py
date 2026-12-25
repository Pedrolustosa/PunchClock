from dataclasses import dataclass, field
from datetime import date

from punch_clock.modules.reports.application.employee_filter import EmployeeFilter
from punch_clock.modules.reports.domain.occurrences import OccurrenceType
from punch_clock.shared.team_access import Actor


@dataclass(frozen=True, slots=True)
class OccurrencesQuery:
    date_from: date
    date_to: date
    types: tuple[OccurrenceType, ...] = ()
    filters: EmployeeFilter = EmployeeFilter()
    page: int = 1
    page_size: int = 20
    actor: Actor = field(kw_only=True)
