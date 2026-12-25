from dataclasses import dataclass
from datetime import date
from uuid import UUID

from punch_clock.modules.exports.domain.export_format import ExportFormat, ExportLang
from punch_clock.modules.reports.application.employee_filter import EmployeeFilter
from punch_clock.modules.reports.domain.occurrences import OccurrenceType


@dataclass(frozen=True, slots=True)
class ExportOccurrencesQuery:
    actor_id: UUID
    date_from: date
    date_to: date
    format: ExportFormat
    lang: ExportLang = ExportLang.PT
    types: tuple[OccurrenceType, ...] = ()
    filters: EmployeeFilter = EmployeeFilter()
